import unittest
from synth_workshop.generative import GenerativeController, GenerativeSettings
from synth_workshop.effects import FXSettings

class PredictiveFXTests(unittest.TestCase):
    def test_forecast_prepares_space_then_expires_and_stop_clears(self):
        base=FXSettings(enabled=True,bloom=.6)
        model=GenerativeController(GenerativeSettings(predictive_fx=True,fx_influence=1),base,threaded=False)
        self.addCleanup(model.close)
        for index,note in enumerate((60,62,64,66,68,70)):
            model.observe(note,80,index*15000)
        model.process_pending()
        model.advance(90000-2400)
        future=model.process_pending()
        self.assertIn('Likely C5',future.forecast)
        self.assertLess(future.effective_fx.bloom,base.bloom)
        self.assertLess(future.effective_fx.reverb,base.reverb)
        self.assertFalse(future.plan.intervals)
        model.advance(120000)
        self.assertEqual(model.process_pending().effective_fx,base)
        model.reset_activity()
        self.assertEqual(model.snapshot().effective_fx,base)
        self.assertNotIn('Likely',model.snapshot().forecast)

    def test_cold_model_does_not_guess(self):
        model=GenerativeController(GenerativeSettings(predictive_fx=True),threaded=False)
        self.addCleanup(model.close)
        model.observe(60,80,0)
        self.assertNotIn('Likely',model.process_pending().forecast)
