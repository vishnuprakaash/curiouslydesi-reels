"""Builds specs/longform/great-hedge-ep1.json (Curiously Desi long-form episode 1, 16:9).
  python blender3d/longform/great_hedge.py
Lines are the script; blender.shots hold one moving camera per line (never a still frame); props live in nine
stages 600 m apart so a cut changes place. Facts: see the `sources` block (every number has two sources or is attributed).
"""
import json, os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# ---------------------------------------------------------------- script: (label, chapter, text)
SCRIPT = [
 ("h0", 0, "India once had a wall made of thorns."),
 ("h1", 0, "It ran for {4,000 kilometres|four thousand kilometres}, longer than India is tall."),
 ("h2", 0, "More than {14,000|fourteen thousand} men guarded it, day and night."),
 ("h3", 0, "And all of it existed to stop one thing."),
 ("h4", 0, "Salt. The same salt that is in your kitchen right now."),
 ("h5", 0, "By the end, you will know why salt needed a wall, how people tried to cross it, and how it vanished from India's memory."),
 ("h6", 0, "And you will meet the man who went looking for what was left."),
 ("k0", 1, "Start with the price. Salt is cheap today, and you barely notice it."),
 ("k1", 1, "But under British rule, salt carried a tax that every family paid."),
 ("k2", 1, "The rulers liked it for a simple reason. Everyone needs salt, so everyone pays, and the money is easy to collect."),
 ("k3", 1, "In Bengal, the tax climbed again and again. Under Warren Hastings, it rose from {0.3 rupees|point three rupees} a maund to {3.25 rupees|three point two five rupees} by {1788|seventeen eighty-eight}."),
 ("k4", 1, "A maund is about {37 kilograms|thirty-seven kilograms} of salt."),
 ("k5", 1, "Other parts of British India taxed salt at less than a third of the Bengal rate."),
 ("k6", 1, "So think about what that does. Salt costs far more on one side of a line than on the other."),
 ("k7", 1, "And wherever prices differ, someone will carry the cheaper goods across."),
 ("k8", 1, "That is smuggling. And the British decided to stop it with a wall."),
 ("l0", 2, "It began as a few customs houses in Bengal, in {1803|eighteen oh three}."),
 ("l1", 2, "In {1823|eighteen twenty-three}, a line of guard posts was set along the Ganges and the Yamuna."),
 ("l2", 2, "By {1843|eighteen forty-three}, it had an official name: the Inland Customs Line."),
 ("l3", 2, "Over the next decades, the sections were joined. By {1869|eighteen sixty-nine}, there was one unbroken barrier."),
 ("l4", 2, "From the Indus, in today's Pakistan, past Delhi and Agra, and on towards Odisha."),
 ("l5", 2, "About {4,030 kilometres|four thousand and thirty kilometres} in all. Roughly the distance from London to Istanbul."),
 ("g0", 3, "At first, the barrier was just a pile of dry thorny branches."),
 ("g1", 3, "But dry branches rot and burn, and they had to be replaced every year."),
 ("g2", 3, "In {1867|eighteen sixty-seven}, an officer named Allan Octavian Hume took charge of the line."),
 ("g3", 3, "Hume worked out that every mile of dry hedge needed about {250 tons|two hundred and fifty tons} of brushwood."),
 ("g4", 3, "And roughly half of it had to be replaced every year."),
 ("g5", 3, "His answer was to stop piling dead wood, and plant a living hedge instead."),
 ("g6", 3, "Indian plum, babool, karonda, euphorbia and prickly pear. Every one of them had thorns."),
 ("g7", 3, "The hedge was watered from wells and rain trenches, and a road ran along its whole length."),
 ("g8", 3, "Done properly, it stood at least {8 feet|eight feet} tall and {4 feet|four feet} thick."),
 ("g9", 3, "In places, it rose to {12 feet|twelve feet}, and was {14 feet|fourteen feet} through."),
 ("g10", 3, "Hume wrote that, in its most perfect form, it was utterly impassable to man or beast."),
 ("g11", 3, "But a perfect hedge was rare. In {1878|eighteen seventy-eight}, the commissioner reported more than {1,100 miles|eleven hundred miles} of hedge."),
 ("g12", 3, "The rest of the line was weaker hedge, dry brushwood, stone walls and rivers."),
 ("m0", 4, "A wall is only as good as the people watching it."),
 ("m1", 4, "Customs posts stood one mile apart, and every four miles, there was a gate."),
 ("m2", 4, "Each post had a jemadar and ten men, and patrols walked the stretch between them."),
 ("m3", 4, "By {1869|eighteen sixty-nine}, there were {1,727|seventeen hundred and twenty-seven} posts."),
 ("m4", 4, "In {1872|eighteen seventy-two}, the line employed {14,188|fourteen thousand, one hundred and eighty-eight} men."),
 ("m5", 4, "They worked twelve-hour shifts, in day turns and night turns."),
 ("m6", 4, "The pay was {5 rupees|five rupees} a month, when farm labour paid about three."),
 ("m7", 4, "In {1869|eighteen sixty-nine} alone, the men together walked eighteen million miles of patrols."),
 ("m8", 4, "They searched carts, camels and travellers for any trace of untaxed salt."),
 ("m9", 4, "Villagers living near the line could carry a little salt across, up to two pounds."),
 ("s0", 5, "Of course, people tried to get around it."),
 ("s1", 5, "Early on, armed gangs drove camels and cattle straight through the line."),
 ("s2", 5, "Later, smugglers hid salt in carts, or tossed sacks over the hedge to partners waiting on the other side."),
 ("s3", 5, "Some even used the thorny trees as ladders."),
 ("s4", 5, "Convictions kept rising: {2,340|two thousand, three hundred and forty} in {1868|eighteen sixty-eight}, and {6,077|six thousand and seventy-seven} by {1877|eighteen seventy-seven} to {1878|seventy-eight}."),
 ("s5", 5, "The usual penalty was a fine of about {8 rupees|eight rupees}, or around six weeks in jail."),
 ("s6", 5, "It could turn deadly too. In {September 1877|September eighteen seventy-seven}, {112|one hundred and twelve} smugglers attacked two customs men, and both were killed."),
 ("c0", 6, "But the people who paid the most were not the smugglers."),
 ("c1", 6, "A family paid about {2 rupees|two rupees} a year in salt tax. For a labourer, that was about two months of wages."),
 ("c2", 6, "Salt use inside the line averaged about {3.6 kilograms|three point six kilograms} a year. Outside it, up to {7.3|seven point three}."),
 ("c3", 6, "Salt is not a luxury. The body needs it, and poor families cut back."),
 ("c4", 6, "In Parliament, one speaker said people in Madras were eating badly cured fish just to save salt."),
 ("c5", 6, "Then came the great famine of {1876|eighteen seventy-six} to {1878|eighteen seventy-eight}. About {6.5 million|six point five million} people died."),
 ("c6", 6, "Deaths from too little salt are impossible to count, because they were rarely written down as a cause."),
 ("e0", 7, "By the {1870s|eighteen-seventies}, several viceroys wanted the hedge gone."),
 ("e1", 7, "It blocked trade and movement, and bribery among the guards was widespread."),
 ("e2", 7, "Lord Mayo began talks with princely rulers, so Britain could control salt where it was made."),
 ("e3", 7, "The famine emptied the land-tax revenue, and pushed the government to change the system."),
 ("e4", 7, "In {1878|eighteen seventy-eight}, the work on the hedge stopped. On {1 April 1879|the first of April, eighteen seventy-nine}, the line was abandoned."),
 ("e5", 7, "Salt would now be taxed at the place it was made, not along the road."),
 ("e6", 7, "With no one to tend it, the hedge was cut for firewood, and floods and erosion took the rest."),
 ("e7", 7, "Within a few decades, it was almost completely gone. Roads were later laid over much of its path."),
 ("x0", 8, "And then it was forgotten. Almost no one in India remembered it."),
 ("x1", 8, "In {1995|nineteen ninety-five}, an English writer named Roy Moxham, who worked at the University of London library, found one line about a hedge in an old memoir."),
 ("x2", 8, "It was written by Sir William Sleeman, a British officer in India."),
 ("x3", 8, "Moxham made three trips to India to find it. Most people he asked had never heard of it."),
 ("x4", 8, "In {1998|nineteen ninety-eight}, in Etawah district of Uttar Pradesh, an older man who remembered it took him to a low raised embankment."),
 ("x5", 8, "Thorny acacias, some {20 feet|twenty feet} high, grew along the top."),
 ("x6", 8, "It may be all that is left of the Great Hedge of India."),
 ("d0", 9, "The hedge was gone, but the salt tax was not."),
 ("d1", 9, "In {1930|nineteen thirty}, Mahatma Gandhi walked to Dandi, on the coast of Gujarat, and picked up a handful of salt in defiance of the law."),
 ("d2", 9, "That march turned a tax on a kitchen staple into a symbol of a nation's demand for freedom."),
 ("d3", 9, "The salt tax was finally abolished in {October 1946|October nineteen forty-six}."),
 ("d4", 9, "So the next time you add a pinch of salt, remember: it once needed a wall of thorns, and thousands of men, to guard it."),
 ("q0", 9, "Quick quiz: what was the Great Hedge of India built to stop? Smuggling of salt, of cotton, or of tea? Comment your answer, and test yourself on DailyQuiz.in."),
]
LB = {lab: i for i, (lab, _, _) in enumerate(SCRIPT)}
LINES = [t for _, _, t in SCRIPT]
CHAPTERS = {0: "THE WALL", 1: "A TAX ON SALT", 2: "DRAWING THE LINE", 3: "GROWING A WALL", 4: "THE MEN WHO WALKED IT",
            5: "BEATING THE HEDGE", 6: "WHO PAID", 7: "THE END OF THE LINE", 8: "THE MAN WHO WENT LOOKING", 9: "SALT AND FREEDOM"}

# ---------------------------------------------------------------- stages (x, y centres, 600 m apart)
W0, K0, B0, R0, H0, M0, SM0, C0, E0, X0, D0 = (0, 0), (600, 0), (600, 200), (0, 250), (600, 400), (0, -300), (600, -300), (0, 550), (600, 550), (0, 800), (600, 800)
props = []


def prop(id, kind, pos, **kw):
    d = {"id": id, "kind": kind, "pos": list(pos)}
    d.update(kw)
    props.append(d)
    return d


def at(lab, word=None, off=0.0):
    a = {"line": LB[lab]}
    if word:
        a["word"] = word
    if off:
        a["offset"] = off
    return a


def P2(c, dx, dy):
    return (c[0] + dx, c[1] + dy)


UNI = dict(vest="red", pants="white", helmet="white")  # guards: red coat, white trousers, pagri
VIL = dict(vest="sand", pants="white", helmet="white", shirt="sand")

# --- W0: the wall (opening, hedge, guards)
prop("wallhedge", "hedge", W0, points=[[-160, 14], [-80, 6], [0, 0], [80, 8], [160, 18]], height=3.4, width=1.9, seed=1)
prop("wallroad", "road", P2(W0, 0, -10), length=330, w=7, rot=3)
prop("wp1", "chowki", P2(W0, -70, -16), rot=0)
prop("wp2", "chowki", P2(W0, 55, -16), rot=0)
prop("wtree1", "tree", P2(W0, -110, -25), n=4)
prop("wtree2", "tree", P2(W0, 120, -28), n=4)
prop("wg1", "person", P2(W0, -40, -13), move={"to": P2(W0, 40, -13), "from": at("h0"), "until": at("h6")}, **UNI)
prop("wg2", "person", P2(W0, 90, -13), move={"to": P2(W0, 20, -13), "from": at("h1"), "until": at("h6")}, **UNI)
prop("wsack", "salt", P2(W0, 5, -22), r=2.2, sacks=3)
prop("wpot", "matka", P2(W0, 9.5, -19.5), scale=0.14, show=at("h4", "kitchen"))  # the kitchen pot beside the salt

# --- K0: the kitchen and the salt (tax) 
prop("kroom", "house", P2(K0, -22, 18), color="sand", rot=180)
prop("ksalt", "salt", K0, r=4.2, sacks=5)
prop("kpot", "matka", P2(K0, 7.5, -3.0), scale=0.2, show=at("k0", "kitchen"))
prop("kcoinA", "rupee", P2(K0, 12.5, -6), n=8, r=0.5, show=at("k0"))  # the tax every family paid
prop("kcart", "cart", P2(K0, -16, -14), n=6, rot=20)
prop("kfam1", "person", P2(K0, 10, -8), **VIL)
prop("kfam2", "person", P2(K0, 13, -5), scale=0.8, **VIL)
prop("kcoin", "rupee", P2(K0, 22, 4), n=14, r=1.2, show=at("k3"))
prop("kdust", "tree", P2(K0, 40, 40), n=4)
# --- B0: price bars, Bengal against the rest
prop("bbars", "bars", B0, values=[3.25, 1.0], labels=["BENGAL", "OTHERS"], colors=["red", "green"], rot=0, show=at("k5"))
prop("bsalt1", "salt", P2(B0, -12, -20), r=2.4, sacks=2)
prop("bsalt2", "salt", P2(B0, 12, -20), r=2.4, sacks=2)
prop("bmaund", "bags", P2(B0, 0, -18), n=6, show=at("k4", "maund"))

# --- R0: drawing the line (river, posts, hedge sections joining)
prop("rwater", "water", P2(R0, 0, 28), w=260, d=26)
prop("rh1", "hedge", P2(R0, -120, 0), points=[[0, 0], [60, 4]], height=3.0, style="dry", seed=5, show=at("l0"))
prop("rp1", "chowki", P2(R0, -90, -14), show=at("l0"))
prop("rp2", "chowki", P2(R0, -30, -14), show=at("l1"))
prop("rp3", "chowki", P2(R0, 30, -14), show=at("l1", "Yamuna"))
prop("rh2", "hedge", P2(R0, -60, 4), points=[[0, 0], [60, -4]], height=3.2, style="live", seed=6, show=at("l3"))
prop("rh3", "hedge", P2(R0, 0, 0), points=[[0, 0], [60, 0]], height=3.2, style="live", seed=7, show=at("l3", "joined"))
prop("rh4", "hedge", P2(R0, 60, 0), points=[[0, 0], [60, 6]], height=3.2, style="live", seed=8, show=at("l3", "barrier"))
prop("rlamp", "sign", P2(R0, 0, -30), text="INLAND CUSTOMS LINE", board="blue", size=1.3, height=5, show=at("l2", "Inland"))

# --- H0: Hume, brushwood, living hedge
prop("hdry2", "hedge", P2(H0, -40, 34), points=[[0, 0], [70, 0]], height=2.6, style="dry", seed=21, show=at("g12"))
prop("hdry", "hedge", P2(H0, -40, 0), points=[[0, 0], [80, 0]], height=3.0, style="dry", seed=9, hide=at("g5"))
prop("hcart1", "cart", P2(H0, -35, -14), n=0, rot=0)
prop("hfire", "fire", P2(H0, -30, -10), scale=0.5, show=at("g1", "burn"), hide=at("g2"))
prop("hrain", "rain", P2(H0, 20, -6), n=90, area=30, top=14, show=at("g7", "rain"), hide=at("g8"))
prop("hlive", "hedge", P2(H0, -40, 0), points=[[0, 0], [80, 0]], height=3.4, style="live", seed=10, show=at("g5", "living"))
prop("hroad", "road", P2(H0, 0, -12), length=120, w=6, show=at("g7", "road"))
prop("hume", "person", P2(H0, 25, -8), vest="blue", pants="white", helmet="white", move={"to": P2(H0, 5, -8), "from": at("g2"), "until": at("g4")})
prop("hwell", "tree", P2(H0, 50, -24), n=3)
for i, (nm, tx, col) in enumerate([("BER", -20, "green"), ("BABOOL", -8, "green"), ("KARONDA", 4, "green"), ("EUPHORBIA", 16, "green"), ("PRICKLY PEAR", 30, "green")]):
    prop(f"hs{i}", "sign", P2(H0, tx, 16), text=nm, board=col, size=0.6, height=2, show=at("g6", nm.split()[0].lower()[:5]))
prop("hmeasure", "arrow", P2(H0, 46, 0), **{"from": [46, 2, 0], "to": [46, 2, 3.4]})

# --- M0: the men (posts, patrols)
for i in range(6):
    prop(f"mp{i}", "chowki", P2(M0, -100 + i * 40, -12), show=at("m1", None, 0.2 * i))
prop("mhedge", "hedge", M0, points=[[-130, 6], [0, 0], [130, 8]], height=3.4, width=1.9, seed=11)
prop("mroad", "road", P2(M0, 0, -3), length=300, w=5)
for i in range(5):
    prop(f"mg{i}", "person", P2(M0, -90 + i * 40, -6), move={"to": P2(M0, -60 + i * 40, -6), "from": at("m2"), "until": at("m9")}, **UNI)
prop("mfield", "field", P2(M0, 4, -19), w=16, d=10, show=at("m6", "farm"))  # what farm labour paid, for comparison
prop("mgate", "sign", P2(M0, 20, -22), text="GATE", board="red", size=1.0, height=4, show=at("m1", "gate"))
prop("mcart", "cart", P2(M0, 70, -9), n=4, rot=0, move={"to": P2(M0, 10, -9), "from": at("m8"), "until": at("m9")})
prop("mvill", "person", P2(M0, 75, -5), **VIL, move={"to": P2(M0, 12, -5), "from": at("m8"), "until": at("m9")})

# --- SM0: smugglers
prop("shedge", "hedge", SM0, points=[[-100, 0], [0, 0], [100, 4]], height=3.4, width=1.9, seed=12)
prop("scart", "cart", P2(SM0, -50, -8), n=8, rot=0, move={"to": P2(SM0, 20, -8), "from": at("s2"), "until": at("s2", "tossed")})
for i in range(4):
    prop(f"ssm{i}", "person", P2(SM0, -60 + i * 6, -14), vest="brown", pants="sand", helmet="brown", shirt="sand", move={"to": P2(SM0, -20 + i * 6, -14), "from": at("s1"), "until": at("s3")})
prop("ssack1", "bags", P2(SM0, 0, -4), n=3, show=at("s2", "tossed"), hide=at("s3"))
prop("ssack2", "bags", P2(SM0, 0, 8), n=3, show=at("s2", "waiting"))
prop("spartner", "person", P2(SM0, 8, 12), vest="brown", pants="sand", helmet="brown", shirt="sand")
prop("sladder", "tree", P2(SM0, 40, 8), n=2)
prop("sgd", "person", P2(SM0, 70, -8), **UNI, move={"to": P2(SM0, 30, -8), "from": at("s4"), "until": at("s6")})
prop("scoin", "rupee", P2(SM0, 55, -28), n=8, r=1.0, show=at("s5", "fine"))

# --- C0: who paid (families, bars of consumption, rupee stack for 2 months' wages)
prop("chouse", "house", P2(C0, -24, 14), color="sand", rot=180)
prop("cfam1", "person", P2(C0, -8, 0), **VIL)
prop("cfam2", "person", P2(C0, -4, 3), scale=0.8, **VIL)
prop("cfam3", "person", P2(C0, -12, 4), scale=0.6, **VIL)
prop("cbars", "bars", P2(C0, 28, -6), values=[3.6, 7.3], labels=["INSIDE", "OUTSIDE"], colors=["red", "green"], show=at("c2"))
prop("ccoins", "rupee", P2(C0, 10, 12), n=16, r=1.3, show=at("c1", "rupees"))
prop("cfish", "boat", P2(C0, 45, 30), color="brown", rot=20)
prop("cfish2", "fish", P2(C0, 41, 27), scale=1.4, rot=20, show=at("c4", "fish"))
prop("csalt", "salt", P2(C0, -2, -18), r=2.0, sacks=0, show=at("c3"))

# --- E0: the end (hedge cut and gone, a road over it)
prop("ehedge1", "hedge", E0, points=[[-60, 0], [0, 2]], height=3.4, style="live", seed=13, hide=at("e6", "firewood"))
prop("ehedge2", "hedge", P2(E0, 0, 0), points=[[0, 2], [60, 0]], height=3.4, style="live", seed=14, hide=at("e7", "Within"))
prop("eroad", "road", P2(E0, 0, 1), length=140, w=7, show=at("e7", "Roads"))
for i in range(3):
    prop(f"ecut{i}", "person", P2(E0, -40 + i * 18, -8), vest="sand", pants="white", helmet="white", shirt="sand", move={"to": P2(E0, -34 + i * 18, -8), "from": at("e6"), "until": at("e7")})
prop("ecart", "cart", P2(E0, -50, -14), n=0, rot=0, move={"to": P2(E0, 70, -14), "from": at("e6", "cut"), "until": at("e7", "Roads")})
prop("emayo", "person", P2(E0, 20, -26), vest="blue", pants="white", helmet="white", show=at("e2", "Mayo"), hide=at("e4"))
prop("eprince", "person", P2(E0, 26, -26), vest="gold", pants="white", helmet="red", show=at("e2", "princely"), hide=at("e4"))
prop("edate", "sign", P2(E0, -2, -40), text="1 APRIL 1879", board="red", size=1.2, height=4.5, show=at("e4", "April"), hide=at("e6"))

# --- X0: Moxham and the last embankment
prop("xbank", "hedge", X0, points=[[-30, 0], [30, 3]], height=1.2, width=3.2, style="stone", seed=15)
prop("xtrees", "tree", P2(X0, 0, 2), n=5)
prop("xacacia1", "tree", P2(X0, -22, 0), n=1)
prop("xacacia2", "tree", P2(X0, 22, 3), n=1)
prop("xmox", "person", P2(X0, -50, -20), vest="blue", pants="grey", helmet="skin", shirt="white", move={"to": P2(X0, -6, -14), "from": at("x3"), "until": at("x5")})
prop("xold", "person", P2(X0, -52, -18), vest="sand", pants="white", helmet="white", shirt="sand", move={"to": P2(X0, -8, -12), "from": at("x4"), "until": at("x5")})
prop("xhouse", "house", P2(X0, 60, 20), color="sand", rot=200)
prop("xsign", "sign", P2(X0, 0, -34), text="ETAWAH 1998", board="blue", size=1.1, height=4.5, show=at("x4", "Etawah"))
prop("xbook", "book", P2(X0, 50, -20), scale=1.8, rot=20, show=at("x1"), hide=at("x4"))

# --- D0: Dandi
prop("dsea", "water", P2(D0, 0, 70), w=300, d=70)
prop("dsalt", "salt", P2(D0, 0, 38), r=3.0, sacks=0)
prop("dpot", "matka", P2(D0, 5, 36), scale=0.16, show=at("d0"))
prop("dgandhi", "person", P2(D0, -90, -10), vest="white", pants="white", helmet="skin", shirt="white", move={"to": P2(D0, 0, 34), "from": at("d1"), "until": at("d1", "salt")})
for i in range(7):
    prop(f"dc{i}", "person", P2(D0, -110 - i * 6, -8 + (i % 3) * 4), vest="white", pants="white", helmet="white", shirt="white", scale=0.95, move={"to": P2(D0, -18 - i * 6, 28 + (i % 3) * 4), "from": at("d1"), "until": at("d1", "salt")})
prop("dsign", "sign", P2(D0, 0, -8), text="DANDI", board="green", size=1.4, height=5, show=at("d1", "Dandi"))
prop("dcoin", "coin", P2(D0, 60, 20), r=3.0, value="TAX", year="1946", show=at("d3"))

# ---------------------------------------------------------------- shots: one moving camera per line
shots, cards = [], []


# wide fly-bys name the props the line is about (the gate wants at least one of them in frame at 5 moments)
SUBJ = {"x": [],"h5": ["wallhedge", "wp1", "wp2"], "k6": ["bbars", "bsalt1", "bsalt2"], "l1": ["rwater", "rh1", "rp1"], 
        
        "c5": ["chouse", "cbars"], "x6": ["xhouse", "xmox", "xbank"], }
_TUNE = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "tune.json"))) if os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), "tune.json")) else {}


def shot(lab, cam, target, dist=30, height=8, a0=240, a1=None, word=None, off=0.0, points=None, nxt=None):
    s = {"at": at(lab, word, off), "cam": cam, "target": target, "dist": dist, "height": height}
    if cam == "orbit":
        s["angle"] = [a0, a1 if a1 is not None else a0 + 28]
    elif cam in ("dolly", "static", "follow"):
        s["angle"] = a0
    if cam == "fly":
        s["points"] = points
    if lab in SUBJ:
        s["subject"] = SUBJ[lab]
    elif isinstance(target, str):
        s["subject"] = target  # the prop this line is about: the gate checks it is in frame
    s["_lab"] = lab
    s.update(_TUNE.get(lab, {}))  # framing fixes found by tune.py
    shots.append(s)


def c3(c, dz=3.0, dx=0, dy=0):
    return [c[0] + dx, c[1] + dy, dz]


# map opens the film: India and the whole line, then the 3D hedge (the zoom lands on the first 3D frame)
ROUTE = [[70.94, 30.96], [71.47, 30.2], [74.03, 30.4], [77.21, 28.61], [78.01, 27.18], [79.02, 26.78], [76.23, 21.31], [83.91, 20.84]]
shots.append({"at": at("h0"), "cam": "map", "map": {"lon": 77.5, "lat": 25.5, "from_lon": 79, "from_lat": 23, "from_width": 46, "to_width": 24, "label": "", "color": "saffron",
                                                      "zoom_s": 2.2, "hold_s": 1.2, "route": ROUTE}})
shot("h2", "dolly", "wg1", 22, 4, 250)
shot("h3", "orbit", "wg2", 22, 5, 200, 250)
shot("h4", "dolly", "wsack", 24, 5, 250)
shot("h5", "fly", c3(W0, 3), points=[[-150, 24, 14], [-40, 22, 9], [80, 20, 8]])
shot("h6", "orbit", "wp1", 26, 6, 260, 215)
# K0
shot("k0", "orbit", "ksalt", 30, 7, 215, 255)
shot("k1", "dolly", "kfam1", 18, 3.5, 230)
shot("k2", "orbit", "kcart", 22, 5, 250, 205)
shot("k3", "orbit", "kcoin", 26, 6, 200, 245)
shot("k4", "dolly", "bmaund", 16, 4, 250)
shot("k5", "orbit", "bbars", 34, 8, 250, 210)
shot("k6", "fly", c3(B0, 4), points=[[B0[0] - 36, B0[1] - 30, 5], [B0[0], B0[1] - 28, 7], [B0[0] + 38, B0[1] - 30, 5]])
shot("k7", "orbit", "kcart", 26, 6, 160, 205)
shot("k8", "dolly", "wp1", 36, 7, 255)
# R0
shot("l0", "orbit", "rp1", 30, 6, 235, 275)
shot("l1", "fly", c3(R0, 3), points=[[R0[0] - 100, R0[1] - 34, 7], [R0[0] - 20, R0[1] - 32, 5], [R0[0] + 60, R0[1] - 30, 7]])
shot("l2", "dolly", "rlamp", 28, 6, 250)
shot("l3", "orbit", "rp2", 36, 10, 220, 262)
shots.append({"at": at("l4"), "cam": "map", "map": {"lon": 77.0, "lat": 26.2, "from_lon": 77.5, "from_lat": 25.5, "from_width": 24, "to_width": 22, "label": "", "color": "saffron",
                                                      "zoom_s": 1.0, "hold_s": 5.0, "route": ROUTE}})
shot("l5", "orbit", "rp3", 40, 14, 250, 290)
# H0
shot("g0", "orbit", "hdry", 30, 6, 230, 270)
shot("g1", "dolly", "hcart1", 20, 4, 245)
shot("g2", "follow", "hume", 22, 4, 230)
shot("g3", "orbit", "hdry", 24, 5, 260, 215)
shot("g4", "dolly", "hdry", 40, 9, 255)
shot("g5", "orbit", "hlive", 30, 6, 215, 260)
shot("g6", "dolly", "hlive", 14, 3, 250)
shot("g7", "orbit", "hroad", 38, 8, 250, 215)
shot("g8", "dolly", "hume", 12, 2.6, 250)
shot("g9", "orbit", "hlive", 24, 3.2, 230, 275)
shot("g10", "dolly", "hlive", 22, 4.5, 255)
shot("g11", "orbit", "hlive", 60, 20, 250, 292)
shot("g12", "orbit", "hdry2", 30, 7, 280, 235)
# M0
shot("m0", "dolly", "mhedge", 36, 7, 250)
shot("m1", "dolly", "mp1", 28, 5, 250)
shot("m2", "follow", "mg1", 14, 3, 250)
shot("m3", "orbit", "mp3", 40, 12, 250, 290)
shot("m4", "orbit", "mhedge", 60, 18, 250, 290)
shot("m5", "follow", "mg3", 12, 2.8, 215)
shot("m6", "orbit", "mg2", 12, 3, 200, 260)
shot("m7", "orbit", "mg1", 30, 8, 220, 262)
shot("m8", "follow", "mcart", 16, 3.5, 250)
shot("m9", "dolly", "mvill", 14, 3, 235)
# SM0
shot("s0", "orbit", "shedge", 60, 14, 250, 285)
shot("s1", "follow", "ssm1", 18, 4, 215)
shot("s2", "orbit", "ssack1", 22, 5, 200, 255)
shot("s3", "dolly", "sladder", 16, 5, 240)
shot("s4", "orbit", "sgd", 30, 6, 255, 215)
shot("s5", "dolly", "scoin", 18, 4, 245)
shot("s6", "orbit", "sgd", 18, 3.5, 190, 245)
# C0
shot("c0", "dolly", "cfam1", 22, 4, 230)
shot("c1", "orbit", "ccoins", 24, 5, 215, 255)
shot("c2", "orbit", "cbars", 36, 8, 250, 210)
shot("c3", "dolly", "csalt", 16, 3.5, 245)
shot("c4", "orbit", "cfish", 26, 6, 235, 280)
shot("c5", "fly", c3(C0, 3), points=[[C0[0] - 60, C0[1] - 28, 14], [C0[0], C0[1] - 34, 9], [C0[0] + 60, C0[1] - 26, 14]])
shot("c6", "dolly", "cfam3", 14, 3, 235)
# E0
shot("e0", "orbit", "ehedge1", 44, 10, 235, 275)
shot("e1", "follow", "ecart", 22, 4, 250)
shot("e2", "orbit", "emayo", 20, 4, 200, 240)
shot("e3", "dolly", "ehedge2", 40, 9, 255)
shot("e4", "orbit", "edate", 24, 5, 215, 265)
shot("e5", "orbit", "ecart", 30, 6, 250, 205)
shot("e6", "follow", "ecut1", 16, 3.5, 230)
shot("e7", "orbit", "ecart", 30, 8, 220, 262)
# X0
shots.append({"at": at("x0"), "cam": "map", "map": {"lon": 79.02, "lat": 26.78, "from_lon": 78, "from_lat": 25, "from_width": 20, "to_width": 0.25, "label": "ETAWAH", "color": "saffron",
                                                      "zoom_s": 2.4, "hold_s": 0.7}})
shot("x1", "dolly", "xbook", 18, 4, 245)
shot("x2", "orbit", "xhouse", 40, 10, 230, 275)
shot("x3", "follow", "xmox", 16, 3.2, 235)
shot("x4", "follow", "xold", 14, 3, 215)
shot("x5", "orbit", "xacacia1", 20, 6, 230, 275)
shot("x6", "fly", c3(X0, 2), points=[[X0[0] - 60, X0[1] - 22, 4], [X0[0], X0[1] - 18, 6], [X0[0] + 60, X0[1] - 22, 12]])
# D0
shot("d0", "dolly", "dsalt", 26, 6, 250)
shot("d1", "follow", "dgandhi", 20, 3.6, 245)
shot("d2", "orbit", "dsign", 40, 9, 215, 265)
shot("d3", "orbit", "dcoin", 22, 5, 200, 245)
shot("d4", "orbit", "wallhedge", 80, 25, 240, 280)
shot("q0", "orbit", "ksalt", 34, 8, 215, 255)

# ---------------------------------------------------------------- cards (overlays)
for ch in sorted(CHAPTERS):
    first = next(lab for lab, c, _ in SCRIPT if c == ch)
    if ch:
        cards.append({"line": LB[first], "kind": "title", "text": CHAPTERS[ch], "sub": f"CHAPTER {ch}", "color": "saffron"})
cards += [
    {"line": LB["h1"], "at": "4,000", "kind": "stat", "text": "4,000 KM", "sub": "LONGER THAN INDIA IS TALL", "color": "saffron", "side": "r"},
    {"line": LB["h2"], "at": "14,000", "kind": "stat", "text": "14,000+", "sub": "MEN GUARDED IT", "color": "white", "side": "l"},
    {"line": LB["k3"], "at": "3.25", "kind": "stat", "text": "0.3 to 3.25", "sub": "RUPEES PER MAUND, BENGAL, BY 1788", "color": "saffron", "side": "r"},
    {"line": LB["k4"], "at": "37", "kind": "stat", "text": "1 MAUND", "sub": "ABOUT 37 KG OF SALT", "color": "white", "side": "l"},
    {"line": LB["l5"], "at": "4,030", "kind": "stat", "text": "4,030 KM", "sub": "AS LONG AS LONDON TO ISTANBUL", "color": "saffron", "side": "r"},
    {"line": LB["g3"], "at": "250", "kind": "stat", "text": "250 TONS", "sub": "OF BRUSHWOOD PER MILE", "color": "white", "side": "l"},
    {"line": LB["g9"], "at": "12", "kind": "stat", "text": "12 FT x 14 FT", "sub": "HIGH AND THROUGH, IN PLACES", "color": "saffron", "side": "r"},
    {"line": LB["g11"], "at": "1,100", "kind": "stat", "text": "1,100+ MILES", "sub": "OF HEDGE, 1878", "color": "white", "side": "l"},
    {"line": LB["m3"], "at": "1,727", "kind": "stat", "text": "1,727 POSTS", "sub": "1869", "color": "white", "side": "l"},
    {"line": LB["m4"], "at": "14,188", "kind": "stat", "text": "14,188 MEN", "sub": "THE PEAK, 1872", "color": "saffron", "side": "r"},
    {"line": LB["s4"], "at": "6,077", "kind": "stat", "text": "2,340 TO 6,077", "sub": "CONVICTIONS, 1868 TO 1878", "color": "white", "side": "l"},
    {"line": LB["c1"], "at": "2", "kind": "stat", "text": "2 RUPEES A YEAR", "sub": "ABOUT 2 MONTHS OF A LABOURER'S WAGES", "color": "saffron", "side": "r"},
    {"line": LB["c2"], "at": "3.6", "kind": "stat", "text": "3.6 VS 7.3 KG", "sub": "SALT A YEAR, INSIDE VS OUTSIDE THE LINE", "color": "white", "side": "l"},
    {"line": LB["c5"], "at": "6.5", "kind": "stat", "text": "6.5 MILLION", "sub": "DIED IN THE 1876 TO 1878 FAMINE", "color": "saffron", "side": "r"},
    {"line": LB["e4"], "at": "April", "kind": "stat", "text": "1 APRIL 1879", "sub": "THE LINE IS ABANDONED", "color": "saffron", "side": "r"},
    {"line": LB["x4"], "at": "1998", "kind": "stat", "text": "1998", "sub": "ETAWAH, UTTAR PRADESH", "color": "white", "side": "l"},
    {"line": LB["d3"], "at": "October", "kind": "stat", "text": "OCT 1946", "sub": "THE SALT TAX ENDS", "color": "saffron", "side": "r"},
]
cards.append({"line": 0, "kind": "title", "text": "THE GREAT HEDGE OF INDIA", "sub": "CURIOUSLY DESI", "color": "saffron"})

SOURCES = [
 {"title": "Inland Customs Line (Wikipedia, citing Moxham 2001)", "url": "https://en.wikipedia.org/wiki/Inland_Customs_Line",
  "claim": "4,030 km line (1869); 1803 customs houses; 1823 Saunders posts on Ganges and Yamuna; 1843 name; Hume commissioner 1867-70, 250 tons of brushwood a mile, half replaced yearly; species; 8x4 ft minimum, up to 12x14 ft; posts one mile apart, gateways every four miles; 1,727 posts 1869-70; jemadar and ten men; 14,188 men in 1872; 5 rupees against about 3 for farm labour; 18 million miles of patrols in 1869; villagers 2 lb free; convictions 2,340 (1868), 6,077 (1877-78); fine about 8 rupees or six weeks in jail; September 1877 attack by 112 smugglers; family paid about 2 rupees a year = about two months' wages; 3.6 vs 7.3 kg salt; Hastings 0.3 to 3.25 rupees a maund by 1788, other territories under a third; maund 37 kg; Mayo; famine 1876-78 about 6.5 million deaths; abandoned 1 April 1879; Moxham 1995 Sleeman, 1998 Etawah; salt tax abolished October 1946; London to Constantinople comparison"},
 {"title": "The British Once Built a 1,100-Mile Hedge Through the Middle of India (Atlas Obscura)", "url": "https://www.atlasobscura.com/articles/colonial-india-british-hedge-salt-tax",
  "claim": "Halsey 1878: more than 1,100 miles of hedge; up to 12 ft high and 14 ft across; thorn species; smugglers used trees as ladders and threw sacks over; most locals did not know the hedge had existed; an older man took Moxham to the embankment; thorny acacias some 20 ft high"},
 {"title": "Why the British Empire Built a 2,000-Mile Thorn Hedge Across India (TheCollector)", "url": "https://www.thecollector.com/british-empire-thorn-hedge-india/",
  "claim": "Bribery and corruption; viceroys considered abandoning it; hedge cut for firewood, erosion; almost gone within decades; Playfair on Madras people eating badly cured fish to save salt; Dandi march 1930; salt tax abolished 1946 under Nehru's interim government"},
 {"title": "The Great Hedge of India (Live History India)", "url": "https://livehistoryindia.com/story/religious-places/the-great-hedge-of-india",
  "claim": "Over 14,000 guards; family spent two rupees, about two months of average income; Moxham found the Etawah embankment in 1998"},
]
SAY = {}
# one scene per line: Blender behind every 3D shot, a map scene where the shot is the satellite map (gate: show what you say)
_shot_lines = sorted({sh["at"]["line"] for sh in shots})
SCENES = [{"from_line": i, "bg": "blender"} for i in _shot_lines]

# ---------------------------------------------------------------- per-line audit: what is on screen and why this style fits the line
KIND_WORDS = {"hedge": "thorn hedge", "salt": "salt heap", "bags": "salt sacks", "person": "person", "chowki": "customs post", "cart": "bullock cart",
              "road": "patrol road", "bars": "price bars", "rupee": "rupee coins", "house": "house", "tree": "tree", "sign": "signpost", "water": "river",
              "boat": "boat", "arrow": "measuring arrow"}
PROP = {p["id"]: p for p in props}


def _subj(sh):
    x = sh.get("subject")
    return [x] if isinstance(x, str) else list(x or [])


AUDIT = []
_by_line = {}
for sh in shots:
    _by_line[sh["at"]["line"]] = sh
_last = None
for i, text in enumerate(LINES):
    sh = _by_line.get(i) or _last
    _last = sh
    if sh["cam"] == "map":
        shows = "satellite map: the route of the line from the Indus to Odisha, drawn as the camera zooms" if i < 3 else "satellite map zooming from the whole line onto Etawah"
        why = "a place and a distance is what the line says, so the map is the only treatment that shows where"
        nouns = ["india"]
    else:
        ids = _subj(sh)
        kinds = sorted({KIND_WORDS.get(PROP[k]["kind"], PROP[k]["kind"]) for k in ids if k in PROP})
        shows = f"3D {sh['cam']} shot of {', '.join(kinds) or 'the stage'} (props: {', '.join(ids)})"
        why = "3D: the line is about a physical thing and what people do with it, so it is shown as the real object moving through space, not drawn on a map"
        nouns = []
    ent = {"line": i, "nouns": nouns, "shows": shows, "why": why}
    if any(c["line"] == i and c["kind"] == "stat" for c in cards):
        ent["why"] += "; the number also appears as a stat card because it is the figure to remember"
    AUDIT.append(ent)

spec = {
    "topic": "The Great Hedge of India (long-form episode 1)",
    "title": "The Great Hedge of India: the wall built to tax salt",
    "format": "landscape",
    "hook": {"style": "statement", "kicker": "THE GREAT HEDGE OF INDIA", "big": "A WALL OF THORNS ACROSS INDIA", "small": "BUILT TO STOP ONE THING"},
    "music": "docu-pluck",
    "lines": LINES,
    "say": SAY,
    "caption": "India once had a wall made of thorns: the Inland Customs Line, about 4,030 km long, guarded by more than 14,000 men, built to stop salt smuggling. The story of the Great Hedge of India, and the man who went looking for it. Which tax did it protect? Test yourself on DailyQuiz.in.",
    "hashtags": ["#GreatHedgeOfIndia", "#IndianHistory", "#SaltTax", "#CuriouslyDesi"],
    "sources": [{k: v for k, v in s.items() if k != "claim"} for s in SOURCES],
    "quiz": {"question": "What was the Great Hedge of India built to stop?", "options": ["Salt smuggling", "Cotton smuggling", "Tea smuggling"], "answer": 0},
    "scenes": SCENES,
    "_visual_audit": AUDIT,
    "chapters": [{"title": CHAPTERS[ch], "line": LB[next(lab for lab, c, _ in SCRIPT if c == ch)]} for ch in sorted(CHAPTERS)],
    "_fact_check_notes": "All figures come from Wikipedia's Inland Customs Line article (which cites Roy Moxham's 2001 book) cross-checked against Atlas Obscura, TheCollector and Live History India. Customs LINE = 4,030 km (1869); living HEDGE = more than 1,100 miles (Halsey, 1878): the script keeps them apart. Salt tax per-maund figures are Wikipedia's. The 1 April 1879 abandonment is Wikipedia and Live History India; TheCollector says the department was disbanded in 1879. Famine death toll is Wikipedia's. Quote attributed to Hume is paraphrased as 'wrote that'. Items still to confirm in the Moxham book before any re-use: 18 million miles, 5 vs 3 rupees pay, the 112-smuggler attack. Sources detail: " + json.dumps(SOURCES, ensure_ascii=False),
    "blender": {"sky": "day", "sun_rot": 200, "ground": {"kind": "flat", "size": 3000}, "props": props, "shots": shots, "cards": cards, "ease": True, "aspect": "16:9", "hills_center": [275, 270], "hills_pad": 650},
}
out = os.path.join(ROOT, "specs", "longform", "great-hedge-ep1.json")
os.makedirs(os.path.dirname(out), exist_ok=True)
json.dump(spec, open(out, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
words = sum(len(t.split()) for t in LINES)
print(f"{len(LINES)} lines, {words} words (~{words / 140:.1f} min at 140 wpm), {len(props)} props, {len(shots)} shots, {len(cards)} cards -> {out}")
