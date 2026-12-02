from unittest import TestCase
from unittest.mock import Mock
from dataclasses import replace
from synth_workshop.duet import DuetSettings,SCALES
from synth_workshop.keyboard_guide import scale_notes,draw_keys,legend


class KeyboardGuideTests(TestCase):
    def test_every_key_and_scale_is_transposed_exactly(self):
        for key in range(12):
            for scale,intervals in SCALES.items():
                s=DuetSettings(key=key,scale=scale)
                self.assertEqual(scale_notes(s),{(key+i)%12 for i in intervals})
                self.assertEqual(scale_notes(s),scale_notes(replace(s,enabled=True)))

    def test_minor_and_sharp_keys_have_visible_markers_without_remapping_notes(self):
        for settings in (DuetSettings(key=0,scale='Minor'),DuetSettings(key=6,scale='Major')):
            canvas=Mock();canvas.winfo_width.return_value=1000;canvas.winfo_height.return_value=60
            before=replace(settings)
            draw_keys(canvas,60,60,{61},settings,lambda n:str(n))
            calls=canvas.create_rectangle.call_args_list
            self.assertEqual(len(calls),13)
            for call in calls:
                tags=call.kwargs['tags'];note=int(tags[0].split(':')[1])
                self.assertEqual('in-scale' in tags,note%12 in scale_notes(settings))
                self.assertEqual('tonic' in tags,note%12==settings.key)
                if note==61:self.assertEqual(call.kwargs['fill'],'#65e4df')
                if note not in (60,61) and note%12 not in scale_notes(settings):
                    self.assertIn(call.kwargs['fill'],('#929895','#393e3c'))
            self.assertGreater(canvas.create_polygon.call_count,0)
            self.assertGreater(canvas.create_oval.call_count,0)
            self.assertEqual(before,settings)
            self.assertIn(settings.scale.lower(),legend(settings))
