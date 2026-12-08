# Reel topic queue

The daily run takes the first unticked line that passes the variety rules in
`pipeline/DAILY_TASK.md` (different pillar from the last reel, no overlap with recent topics),
makes the reel, ticks the line and adds it to `topics/history.md`.
Add, remove or reorder lines freely. Format: `- [ ] [PILLAR] topic | "hook"`.
Pillars: KNOW (Know Your India), SCIENCE (Hidden Science), DECODED (India Decoded),
HOW (How It Works), HISTGEO (History & Geography), FAKE (Sounds Fake, Is True).
When every line is ticked, Claude picks fresh topics from the pillars.

- [x] 2026-12-09 [HISTGEO] Why Arunachal sees sunrise about 2 hours before Kutch
- [ ] [SCIENCE] Boiling point and altitude: why dal won't cook in Leh | "In Leh, your dal refuses to cook. Physics is why."
- [ ] [DECODED] Why UPI is free and who pays for it | "UPI costs you nothing. So who is paying?"
- [ ] [KNOW] Right to Information Act | "For ₹10, you can ask the government almost anything."
- [ ] [FAKE] Navapur station, split between Maharashtra and Gujarat | "At this station, the train stops in two states at once."
- [ ] [HOW] How FASTag and RFID work | "Your car pays the toll before you even see the booth."
- [ ] [HISTGEO] Bombay given as a royal wedding dowry in 1661 | "Mumbai was once given away as a wedding gift."
- [ ] [SCIENCE] Why mustard seeds pop in tadka | "Every tadka has hundreds of tiny explosions in it."
- [ ] [DECODED] One Nation, One Grid: how India's power grid runs in sync | "A turbine in Assam and your fan in Chennai spin in sync."
- [ ] [KNOW] 112, the single emergency number | "One number for police, fire and ambulance."
- [ ] [FAKE] Lonar crater lake, made by a meteorite | "A meteorite made a lake in Maharashtra."
- [ ] [HOW] Why rail tracks don't buckle in 48°C heat | "Indian summers try to bend railway tracks every day."
- [ ] [HISTGEO] The Siliguri Corridor, India's "Chicken's Neck" | "India's narrowest and most important strip of land."
- [ ] [SCIENCE] How a matka cools water | "A clay pot is a fridge that needs no electricity."
- [ ] [DECODED] Monsoon to food prices to RBI rates | "A late monsoon can raise your home loan EMI."
- [ ] [KNOW] How the Union Budget is made, including the halwa ceremony | "Before every Budget, the Finance Ministry makes halwa."
- [ ] [FAKE] Bhakra-Nangal train, free to ride | "There's a train in India where nobody buys a ticket."
- [ ] [HOW] How your OTP reaches you in seconds | "Your OTP crosses several systems in a few seconds."
- [ ] [HISTGEO] Why Goa stayed Portuguese until 1961 | "India got freedom in 1947. Goa waited 14 more years."
- [ ] [SCIENCE] Petrichor, the smell of first rain | "That first-rain smell? It's made by bacteria in the soil."
- [ ] [DECODED] Dedicated Freight Corridors | "The railway line that could make your groceries cheaper."
- [ ] [KNOW] What the Constitution actually says about a "national language" | "What does the Constitution actually say about a national language?"
- [ ] [FAKE] Magnetic Hill, Ladakh, is an optical illusion | "The hill where cars roll uphill. Except they don't."
- [ ] [HOW] Mumbai dabbawalas' coding system | "Thousands of lunches a day, and the system runs on paint marks."
- [ ] [HISTGEO] Why Chennai gets its big rain in October to December | "Chennai gets its big rain when the rest of India is drying out."
- [ ] [SCIENCE] Why onions make you cry | "Cutting an onion sets off a chemical weapon."
- [ ] [DECODED] How the ₹ symbol was chosen in 2010 | "The ₹ sign is only about 16 years old. Here's how it won."
- [ ] [SCIENCE] Why mehendi darkens overnight | "Your mehendi keeps getting darker after you wash it off."
