import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

from src.agent.taichung_mvp import TaichungInformationAgent, ToolSpec, parse_intent
from src.domain_rules.taichung_constraints import hourly_fee
from src.services.taichung_prediction import TaichungPredictor, features, tree_predict
from tests.test_taichung_agent_mvp import NOW, query, snapshot
from tools.evaluate_taichung import match_arrival
from tools.train_taichung import export_tree, pair_targets


class CompletionTests(unittest.TestCase):
    def offstreet(self, **kwargs):
        rows = ({"ID":"P1","Position":"Example","Lat":"24.14","Lng":"120.67","TotalCar":"10","TotalMotor":"5","AvailableCarRGB":"G","AvailableMotorRGB":"R"},)
        snap = snapshot("offstreet", age=600, records=rows)
        return TaichungInformationAgent({"off":ToolSpec("off","offstreet","test",lambda:snap)},source_max_age_minutes={"offstreet":1500}, **kwargs)

    def test_daily_offstreet_gate_and_expiry(self):
        agent = self.offstreet()
        self.assertEqual(agent.run(query("offstreet"), NOW).status,"ok")
        self.assertEqual(self.offstreet().run(query("offstreet"),NOW+timedelta(days=1)).status,"no_candidates")

    def test_budget_filters_real_numeric_fee(self):
        catalog = {"entries":{"offstreet:P1":{"name":"Example","fees":{"car":hourly_fee("20元/30分鐘；月票3000元/月")}}}}
        self.assertEqual(self.offstreet(fee_catalog=catalog).run(query(max_budget=30),NOW).status,"no_candidates")
        result = self.offstreet(fee_catalog=catalog).run(query(max_budget=40,require_known_fee=True),NOW)
        self.assertEqual(result.recommendations[0]["budget_constraint"],"WITHIN_BUDGET")
        self.assertEqual(self.offstreet().run(query(max_budget=40,require_known_fee=True),NOW).status,"no_candidates")

    def test_fee_parser_does_not_turn_monthly_fee_into_hourly_or_motorcycle_into_car(self):
        self.assertIsNone(hourly_fee("月租3000元/月")["value"])
        self.assertIsNone(hourly_fee("機車：10元/時")["value"])
        self.assertEqual(hourly_fee("汽車：20元/時；機車：10元/時","motorcycle")["value"],10)
        self.assertEqual(hourly_fee("未收費")["value"],0)

    def test_vehicle_switches_capacity_and_signal(self):
        result = self.offstreet().run(query(vehicle_type="motorcycle"),NOW)
        self.assertEqual(result.recommendations[0]["total_spaces"],5)
        self.assertEqual(result.recommendations[0]["observed_status_signal"]["value"],"R")

    def test_special_spaces_do_not_mix_with_general(self):
        rows = tuple({"Section_ID":"S1","PS_type":str(kind),"Lat":"24.14","Lng":"120.67","status":"0"} for kind in (0,1,2,4))
        registry={"road":ToolSpec("road","roadside","test",lambda:snapshot(records=rows))}
        for kind in ("general","accessible","family"):
            result=TaichungInformationAgent(registry).run(query(space_type=kind),NOW)
            self.assertEqual(result.recommendations[0]["total_spaces"],1)
        self.assertEqual(TaichungInformationAgent(registry).run(query(vehicle_type="motorcycle"),NOW).status,"no_candidates")

    def test_route_distance_filters_when_straight_line_passes(self):
        agent=self.offstreet(walking_router=lambda *args:{"distance_km":1.2,"duration_minutes":15})
        self.assertEqual(agent.run(query(walking_mode="pedestrian_route",max_walk_km=1),NOW).status,"no_candidates")
        self.assertEqual(self.offstreet(walking_router=lambda *args:None).run(query(walking_mode="pedestrian_route"),NOW).status,"no_candidates")

    def test_arrival_constraints_validate(self):
        self.assertEqual(parse_intent(query(arrival_minutes=60)).arrival_minutes,60)
        with self.assertRaises(ValueError): parse_intent(query(arrival_minutes=45))

    def test_review_continuation_is_traced_without_false_rejection(self):
        from web.backend.app import _rejection_reasons
        result=self.offstreet().run(query(previous_query_id='0123456789abcdef'),NOW)
        resumed=[s for s in result.trace if s.get('action')=='resume_with_revised_constraints']
        self.assertEqual(resumed[0]['previous_query_id'],'0123456789abcdef')
        self.assertEqual(_rejection_reasons(list(result.trace)),[])

    def test_pedestrian_request_sends_compact_json(self):
        import httpx
        from unittest.mock import patch
        from src.services.pedestrian_routes import PedestrianRouter
        response=httpx.Response(200,request=httpx.Request('GET','https://example.com'),json={'trip':{'summary':{'length':.5,'time':300}}})
        with patch('src.services.pedestrian_routes.httpx.get',return_value=response) as get:
            result=PedestrianRouter()(24.1,120.6,24.2,120.7)
        sent=get.call_args.kwargs['params']['json']
        self.assertNotIn(' ',sent)
        self.assertEqual(json.loads(sent)['costing'],'pedestrian')
        self.assertEqual(result['duration_minutes'],5)

    def test_gt_uses_first_future_observation_and_never_fills_missing(self):
        t=pd.Timestamp("2026-12-01T00:00:00Z")
        frame=pd.DataFrame({"entity_key":["a"]*4,"observed_at":[t,t+pd.Timedelta(minutes=29),t+pd.Timedelta(minutes=32),t+pd.Timedelta(minutes=80)],
                            "available":[3,0,2,0],"total":[10]*4,"sha256":["0","1","2","3"]})
        truth=match_arrival(frame,"a",t+pd.Timedelta(minutes=30))
        self.assertEqual(truth["available"],2)
        self.assertIsNone(match_arrival(frame,"a",t+pd.Timedelta(minutes=60)))
        pair=pair_targets(frame,30)
        self.assertEqual(pair.iloc[0].target,2)
        self.assertTrue((pair.target_at>=pair.observed_at+pd.Timedelta(minutes=30)).all())

    def test_portable_tree_agrees_with_sklearn(self):
        from sklearn.tree import DecisionTreeClassifier,DecisionTreeRegressor
        x=[[0],[1],[2],[3]]; y=[0,0,1,1]
        regression=DecisionTreeRegressor(random_state=1).fit(x,y)
        classifier=DecisionTreeClassifier(random_state=1).fit(x,y)
        for row in [[.2],[1.8],[3.0]]:
            self.assertEqual(tree_predict(export_tree(regression),row),regression.predict([row])[0])
            self.assertEqual(tree_predict(export_tree(classifier,True),row),classifier.predict_proba([row])[0,1])

    def test_prediction_rejects_training_era_and_stale_inputs(self):
        root=Path(__file__).resolve().parents[1]
        predictor=TaichungPredictor(root/'models/taichung/portable_model.json')
        if predictor.artifact is None: self.skipTest('local model not available')
        end=datetime.fromisoformat(predictor.artifact['evaluation_end'])
        candidate={"source_type":"roadside","space_type":"general","observed_at":end.isoformat(),"observed_available_spaces":5,"total_spaces":10}
        self.assertEqual(predictor.predict(candidate,30,end)['status'],'UNAVAILABLE_AS_OF')
        self.assertEqual(predictor.predict(candidate,30,end+timedelta(minutes=11))['status'],'UNAVAILABLE_QUALITY')
        result=predictor.predict(candidate,30,end+timedelta(minutes=1))
        self.assertEqual(result['status'],'EXPERIMENTAL')
        self.assertGreaterEqual(result['full_probability'],0);self.assertLessEqual(result['full_probability'],1)
        self.assertEqual(datetime.fromisoformat(result['target_time']),end+timedelta(minutes=31))


if __name__ == '__main__': unittest.main()
