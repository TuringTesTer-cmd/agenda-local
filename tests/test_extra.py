import datetime as dt
import unittest
from scripts import extra_sources as x, update_events as u

class ExtraTests(unittest.TestCase):
    def test_exact_news_date(self):
        self.assertEqual(x.explicit_dates(u,"Concierto el 4 de enero de 2027"),{dt.date(2027,1,4)})
        self.assertFalse(x.explicit_dates(u,"Publicado ayer, concierto el jueves"))
    def test_pdf_matches_page(self):
        pages=["Programa cronológico\nDICIEMBRE\nLunes 28\nTaller de arte    17.30    Casa Zabaco\nCarrera popular    18.00    Plaza Mayor",
               "28 de\n diciembre       17.30     Casa Zabaco\n\nTaller de arte",
               "28 de\n diciembre       18.00     Plaza Mayor\n\nCarrera"]
        result=x.pdf_rows(u,pages,2026,dt.date(2026,12,27))
        self.assertEqual(len(result),1)
        self.assertEqual(result[0][-1],2)
        self.assertFalse(x.pdf_rows(u,pages+[pages[1]],2026,dt.date(2026,12,27)))
    def test_published_christmas_data(self):
        import json
        record={"fechaInicio":"2027-01-03T11:00:00Z","titulo":"Cine"}
        raw=("<script>self.__next_f.push("+json.dumps([1,json.dumps({"eventos":[record]})])+")</script>").encode()
        self.assertEqual(x.christmas_rows(raw),[record])
