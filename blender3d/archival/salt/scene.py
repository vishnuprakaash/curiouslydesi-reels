"""THE SALT MARCH (archival prototype, Dec 28 2026): real public-domain photographs of 1930 on one board, one camera over it.

Line numbers are the script ids (1-12). Everything is timed by the voice: doc.L(i) line start, doc.W(i, word) spoken word.
Layout (world px, 4K at zoom 1): the law cluster at the left, the India map in the middle (the route), the beach cluster at the right.
"""
from engine import BigText, Card, Counter, Film, GeoMap, PenMark, Print, Route, Stamp, StringLine, XMarker

INK = (30, 26, 22)
LEFT, MAP_X, RIGHT = -30000, 0, 27000
LBL = dict(size=3.0, label_size=150)


def build_film(doc):
    L, E, W = doc.L, doc.E, doc.W
    film = Film(doc.duration, fps=30, look="wall")
    cam, foc, cue = film.cam, film.focus, film.cue

    india = film.add(GeoMap(doc.map("india"), 36000, look="explainer"))
    sab, dandi = india.place("Sabarmati Ashram"), india.place("Dandi")

    # 1 the title and the marchers photo, 2 the question
    film.add(BigText("THE SALT MARCH", LEFT, -1000, 380, L(1) - 0.1, type_on=0.7, rgb=(244, 240, 232), shadow=False, hit=None))
    film.add(Print("P01", LEFT, 700, 3400, rot=-1.0, t_in=L(1) + 0.15, label="MARCH 1930", label_t=W(2, "salt")))
    cam(0.0, LEFT, -250, 0.5, 0.0)
    cam(L(2) + 0.2, LEFT, 600, 0.95, -0.5)
    cam(E(2) + 0.1, LEFT - 250, 400, 1.15, -0.8)

    # 3 the law, 4 salt is for everyone
    law_x = LEFT + 5000
    film.add(Card(law_x, 300, 3400, 1900, L(3) + 0.1, title="THE SALT LAW", lines=["Only the government may make salt", "Indians must buy it, taxed"],
                  accent=(176, 24, 20), title_size=300, body_size=190))
    film.add(Stamp("ILLEGAL TO MAKE", law_x + 200, 1800, size=250, rot=-7, t_in=W(3, "could") - 0.1))
    film.add(Card(law_x + 4000, 300, 3400, 1900, L(4) + 0.1, title="EVERY FAMILY", lines=["Needs salt", "The poorest most of all"],
                  accent=(60, 90, 140), title_size=300, body_size=200))
    cam(L(3) + 0.5, law_x, 700, 0.62, 0.3)
    cam(W(3, "tax") + 0.2, law_x, 900, 0.7, 0.0)
    cam(L(4) + 0.5, law_x + 4000, 700, 0.62, -0.3)
    cam(E(4) + 0.1, law_x + 4000, 900, 0.7, 0.0)

    # 5 the departure: Naidu welcomes Gandhi, 78 others, the date
    naidu_x = LEFT + 12800
    film.add(BigText("12 MARCH 1930", naidu_x, -2300, 560, L(5) + 0.1, type_on=0.6, rgb=(244, 240, 232), shadow=False, hit=None))
    film.add(Print("P03", naidu_x, 400, 2700, rot=1.5, t_in=L(5) + 0.2, label="GANDHI AT SABARMATI", label_t=W(5, "ashram")))
    film.add(Counter(naidu_x + 3000, 900, 760, 78, W(5, "seventy-eight") - 0.1, dur=0.9, caption="OTHERS WITH HIM"))
    film.add(XMarker(*sab, "SABARMATI ASHRAM", t_in=W(5, "Sabarmati"), side="left", **LBL))
    cam(L(5) + 0.5, naidu_x, -300, 0.7, 0.3)
    cam(W(5, "seventy-eight") + 0.3, naidu_x + 1500, 500, 0.68, 0.0)

    # 6 the route to Dandi
    film.add(XMarker(*dandi, "DANDI", t_in=W(6, "Dandi"), side="right", **LBL))
    film.add(Route(sab, dandi, t_in=W(6, "sea") - 0.1, dur=1.6, bend=0.12, width=44))
    film.add(Counter(MAP_X + 5200, dandi[1] + 700, 760, 240, W(6, "two") - 0.1, dur=1.0, caption="MILES"))
    cam(L(6) + 0.2, (sab[0] + dandi[0]) / 2 - 1500, (sab[1] + dandi[1]) / 2 - 800, 0.26, 0.0)
    cam(W(6, "Dandi") + 0.3, (sab[0] + dandi[0]) / 2 - 1200, (sab[1] + dandi[1]) / 2, 0.36, 0.0)
    cam(E(6) + 0.1, (sab[0] + dandi[0]) / 2 - 1000, (sab[1] + dandi[1]) / 2 + 200, 0.4, 0.0)

    # 7 the crowd grows, 24 days
    film.add(Print("P04", RIGHT - 9600, 500, 3300, rot=-1.0, t_in=L(7) + 0.2, label="CROWDS JOINED", label_t=W(7, "crowds")))
    film.add(Counter(RIGHT - 9600 + 3000, 1100, 760, 24, W(7, "twenty-four") - 0.1, dur=0.9, caption="DAYS"))
    cam(L(7) + 0.5, RIGHT - 9000, 500, 0.62, 0.3)
    cam(E(7) + 0.1, RIGHT - 8700, 550, 0.66, 0.0)

    # 8 the beach, 9 the law broken
    beach = film.add(Print("P02", RIGHT, 300, 3200, rot=1.2, t_in=L(8) + 0.2, label="DANDI BEACH, 1930", label_t=W(8, "beach")))
    film.add(BigText("6 APRIL 1930", RIGHT, -2500, 560, L(8) + 0.1, type_on=0.6, rgb=(244, 240, 232), shadow=False, hit=None))
    film.add(Stamp("LAW BROKEN", RIGHT + 700, 2300, size=300, rot=-8, t_in=W(9, "broke") - 0.1))
    cam(L(8) + 0.5, RIGHT, 300, 0.58, -0.3)
    cam(W(8, "bent") + 0.3, RIGHT - 300, 700, 0.78, 0.0)
    cam(L(9) + 0.3, RIGHT, 900, 0.7, 0.4)
    cam(E(9) + 0.1, RIGHT + 200, 1100, 0.66, 0.0)

    # 10 jailed, 11 the pull-back, 12 the quiz
    film.add(Counter(RIGHT + 4000, 700, 900, 60000, W(10, "sixty") - 0.15, dur=1.2, suffix="+", caption="JAILED"))
    film.add(Card(RIGHT + 4000, -2300, 3600, 1500, L(12) + 0.1, title="QUICK QUIZ", lines=["How many set out with Gandhi?", "Comment your answer"],
                  accent=(176, 24, 20), title_size=260, body_size=170))
    cam(L(10) + 0.6, RIGHT + 2500, 500, 0.5, 0.0)
    cam(W(10, "sixty") + 0.3, RIGHT + 3800, 700, 0.62, -0.3)
    cam(L(11) + 0.4, RIGHT + 2000, 200, 0.34, 0.0)
    cam(L(12) + 0.4, RIGHT + 3500, -1500, 0.5, 0.0)
    cam(film.duration, RIGHT + 2200, -200, 0.34, 0.0)
    film.fade_in, film.fade_out = 0.6, 1.8
    return film
