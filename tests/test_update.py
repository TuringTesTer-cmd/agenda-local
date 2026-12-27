import datetime as dt
import json
import unittest
from scripts import update_events as u

TODAY = dt.date(2026, 12, 27)

class ImportTests(unittest.TestCase):
    def test_calendar_filter_and_clock(self):
        raw = b"""BEGIN:VCALENDAR
BEGIN:VEVENT
UID:one
DTSTART;VALUE=DATE:20261228
DTEND;VALUE=DATE:20261229
SUMMARY:TALLER DE ARTESANIA
DESCRIPTION:17.30 h Casa Zabaco
END:VEVENT
BEGIN:VEVENT
UID:two
DTSTART;VALUE=DATE:20261228
SUMMARY:Carrera popular
END:VEVENT
BEGIN:VEVENT
UID:three
DTSTART;VALUE=DATE:20261226
SUMMARY:Concierto
END:VEVENT
BEGIN:VEVENT
UID:four
DTSTART;VALUE=DATE:20261228
SUMMARY:Concierto en Covarrubias
END:VEVENT
END:VCALENDAR
"""
        items = u.cit_candidates(raw, TODAY)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["time"], "17:30")
        self.assertEqual(items[0]["place"], "Casa Zabaco")
        self.assertEqual(items[0]["category"], "Taller")
        self.assertNotIn("end", items[0])

    def test_locality(self):
        base = dict(id_evento="1", nombre_localidad="Lerma",
                    nombre_provincia="Burgos", fecha_inicio="2026-12-29",
                    titulo="Concierto de invierno", hora_inicio="20:00")
        items = u.jcyl_candidates([base, {**base, "nombre_provincia":"Otra"}], TODAY)
        self.assertEqual(len(items), 1)

    def test_merge_idempotent(self):
        data = {"events": []}
        e = dict(id="cit-test", externalSource="cit", title="Concierto de invierno",
                 start="2026-12-28", time="17:00", category="Música", url=u.CIT_SOURCE)
        self.assertEqual(u.merge(data, [e], False), (1, 0))
        self.assertEqual(u.merge(data, [e], False), (0, 0))
        self.assertEqual(u.merge(data, [{**e, "time":"18:00"}], False), (0, 1))
        self.assertEqual(data["events"][0]["time"], "18:00")

    def test_seed(self):
        u.validate(json.loads((u.DIST/"events.json").read_text()))

if __name__ == "__main__":
    unittest.main()
