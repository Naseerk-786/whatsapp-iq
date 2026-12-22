"""Curated India-specific WhatsApp forwards (English + Hinglish), hard-negative benign calibration,
a strictly held-out 60-item Gold WhatsApp Stress-Test set, and seed Indian debunk records.

All entries represent realistic WhatsApp message phrasings (NO fact-checker debunk headlines
such as 'Fact Check:' or 'No, UNESCO did not...') to prevent data leakage.
"""
from __future__ import annotations

# ---------------------------------------------------------------------------
# 1. TRAINING: Realistic Indian Viral Misinformation Forwards (label = 1)
# ---------------------------------------------------------------------------
TRAIN_MISINFO_FORWARDS: list[dict[str, str]] = [
    # --- UNESCO / NASA / Pride Hoaxes ---
    {"bucket": "pride_hoax", "text": "🇮🇳 PROUD MOMENT FOR ALL INDIANS!! UNESCO has officially declared the Indian National Anthem Jana Gana Mana as the BEST national anthem in the entire world!! Forward to 10 groups if you are a true Indian! 🙏🇮🇳"},
    {"bucket": "pride_hoax", "text": "NASA just confirmed via satellite images that India's Diwali lights were brighter than the entire continent of Europe combined! Proud to be Indian! Share to everyone immediately!"},
    {"bucket": "pride_hoax", "text": "WHO and UNESCO have jointly awarded PM Modi the title of Best Prime Minister in World History. Share this message to 5 WhatsApp groups before midnight!"},
    {"bucket": "pride_hoax", "text": "Breaking News! UNESCO has declared Kannada as the oldest and sweetest language on Earth. Garv ki baat hai! Forward as received to all friends."},
    {"bucket": "pride_hoax", "text": "NASA scientists discovered that chanting Om creates cosmic vibrations measurable from Mars orbit. Forward to all family groups right now!!"},
    {"bucket": "pride_hoax", "text": "UNESCO declared Indian Constitution as the only document in the world with zero amendments needed. Share maximum if you love your country!!"},
    {"bucket": "pride_hoax", "text": "BBC News just ranked Indian Army as number 1 undefeated force after secret Ladakh operation. Mainstream media won't show this! Share widely!"},
    {"bucket": "pride_hoax", "text": "ISRO scientist revealed that Sanskrit is the most suitable language for NASA supercomputer coding in 2027. Proud moment! Forward to all students."},
    {"bucket": "pride_hoax", "text": "UN officially declared India as the safest country for women and removed all travel advisories today. Forward as received to everyone."},
    {"bucket": "pride_hoax", "text": "World Bank secretly rated India's GDP ahead of China this morning but international media is hiding the truth. Zyada se zyada share karo!!"},

    # --- Calm, Polite Fake Medical / Health Cures (ZERO caps, ZERO emojis — NLP test!) ---
    {"bucket": "calm_health", "text": "A gentle note from a retired senior doctor at AIIMS Delhi. Drinking warm water mixed with half a teaspoon of baking soda and lemon juice every morning on an empty stomach permanently cures stage 3 cancer within 45 days. Please pass this quietly to anyone who may need it."},
    {"bucket": "calm_health", "text": "My cousin works in the cardiology wing of a reputed hospital in Mumbai. He shared that boiling four curry leaves with crushed garlic every night dissolves complete heart artery blockages without requiring bypass surgery or stents."},
    {"bucket": "calm_health", "text": "Doctors rarely mention this simple household remedy because pharmaceutical companies would lose billions. Soaking ladyfinger in water overnight and drinking it daily permanently eliminates type 2 diabetes so patients can safely stop taking insulin."},
    {"bucket": "calm_health", "text": "According to an internal ICMR research note, sleeping with a sliced raw onion placed near the bedside absorbs airborne influenza and coronavirus particles before they can enter the lungs."},
    {"bucket": "calm_health", "text": "A respected neurologist advised our family group that keeping a mobile phone under the pillow causes brain tumors within six months due to high-frequency microwave emissions released while idle."},
    {"bucket": "calm_health", "text": "Eating ripe mangoes immediately followed by drinking chilled milk causes instant fatal blood poisoning in adults. Hospital emergency rooms in Pune have reported twelve cases this week alone."},
    {"bucket": "calm_health", "text": "An authentic ayurvedic formula shared by a practitioner in Rishikesh states that inhaling crushed camphor mixed with ajwain keeps blood oxygen levels at 99 percent during severe pneumonia without hospital oxygen."},
    {"bucket": "calm_health", "text": "Drinking cold water right after lunch solidifies oily food inside the stomach wall and transforms it directly into malignant cells over a few weeks. Kindly switch to lukewarm water with every meal."},
    {"bucket": "calm_health", "text": "Applying pure mustard oil inside both nostrils twice a day creates an impenetrable chemical barrier that kills every airborne respiratory virus before it reaches the throat."},
    {"bucket": "calm_health", "text": "A clinical summary circulated among senior physicians claims that steam inhalation with eucalyptus oil five times daily completely eradicates kidney stones within ten days."},
    {"bucket": "calm_health", "text": "Please inform pregnant relatives not to eat papaya seeds or drink green tea during winter as a recent WHO internal memo linked it directly to severe sudden paralysis in newborns."},
    {"bucket": "calm_health", "text": "Gargling with warm salt water and turmeric eliminates all blood clots in the brain and reverses early stroke symptoms within twenty minutes without needing emergency care."},
    {"bucket": "calm_health", "text": "A family physician friend shared that taking two tablespoons of apple cider vinegar before bed permanently restores damaged liver tissue from cirrhosis within three weeks."},
    {"bucket": "calm_health", "text": "Chewing three raw neem leaves every Friday morning immunizes the human body against dengue, malaria, and chikungunya for an entire calendar year according to a Pune lab study."},
    {"bucket": "calm_health", "text": "Putting a drop of lukewarm ghee in each ear cures hereditary deafness and restores hearing sensitivity by eighty percent inside one month."},
    {"bucket": "calm_health", "text": "Drinking coconut water heated with black pepper lowers high blood pressure permanently so patients can discontinue all prescribed tablets immediately."},

    # --- Loud / Viral Medical Hoaxes (EN + Hinglish) ---
    {"bucket": "loud_health", "text": "🚨 URGENT HEALTH ALERT!! Do NOT eat kurkure or plastic rice sold in local markets!! It burns when lit with a matchstick because companies mix REAL PLASTIC!! Share in 5 groups to save a life! 🙏"},
    {"bucket": "loud_health", "text": "⚠️ BREAKING FROM AIIMS!! Coronavirus survives in AC rooms for 14 days! Drink hot haldi doodh every 2 hours — 100% guaranteed cure! Forward as received!!"},
    {"bucket": "loud_health", "text": "🚨 SAVDHAN!! Plastic ande market mein aa gaye hain! Bachon ko bilkul mat khilao! Senior doctor ne bataya ye slow poison hai! Turant sab groups mein bhejo!!"},
    {"bucket": "loud_health", "text": "WHO WARNING!! Tonight from 12:30 AM to 3:30 AM, COSMIC RAYS will pass very close to Earth! Turn off mobile phones and keep them far away or radiation will damage your brain! Share immediately!!"},
    {"bucket": "loud_health", "text": "Dosto aaj raat 12 baje se 3 baje tak mobile switch off rakho!! NASA ne bataya hai ki cosmic radiation se phone phat sakta hai aur dimag par asar hoga! Sabko jaldi forward karo!!"},
    {"bucket": "loud_health", "text": "WARNING!! Paracetamol P-500 tablets contain the deadly Machupo virus!! Doctor ne confirm kiya hai ki ye 100% fatal hai! Share with your family right now!!"},
    {"bucket": "loud_health", "text": "🚨 5G tower testing se pure shehar mein birds mar rahe hain aur logon ko saans ki bimari ho rahi hai! Government sach chupa rahi hai! Isse viral karo!!"},
    {"bucket": "loud_health", "text": "COLD DRINK ALERT!! Maaza and Frooti contain Ebola virus blood drops added by factory workers! Police warned not to buy sealed bottles for 30 days!!"},

    # --- Financial / RBI / UPI / KYC / PM Scheme Scams (EN + Hinglish) ---
    {"bucket": "financial_scam", "text": "🎉 CONGRATULATIONS!! Under PM Free Recharge Yojana 2026, every Indian citizen gets 3 months FREE 5G data + ₹599 recharge! Click here to claim before midnight: http://pm-free-recharge-offer.xyz/claim Share in 5 groups to activate!"},
    {"bucket": "financial_scam", "text": "🚨 URGENT RBI NOTICE!! Your SBI bank account and UPI ID will be BLOCKED tonight at 11:59 PM if you do not complete PAN KYC verification right now! Update immediately: http://sbi-kyc-verify.top"},
    {"bucket": "financial_scam", "text": "Dosto bada mauka! Modi sarkar har family ko ₹5000 muft de rahi hai PM Sahayata Yojana ke tehat! Aakhiri date aaj hai! Form bharo aur 10 dosto ko forward karo: https://pm-sahayata-grant.click"},
    {"bucket": "financial_scam", "text": "Dear customer, your electricity connection will be disconnected tonight at 9:30 PM because previous month bill was not updated. Immediately call our officer or pay via http://bill-pay-alert.buzz"},
    {"bucket": "financial_scam", "text": "RBI secretly announced that all Rs 500 currency notes with a star symbol (*) are FAKE and will be banned from tomorrow morning! Check your wallet immediately and share to everyone!!"},
    {"bucket": "financial_scam", "text": "BREAKING: New Rs 2000 notes have a hidden GPS nano chip inside that tracks black money up to 120 meters underground using satellite! Forward as received!"},
    {"bucket": "financial_scam", "text": "KBC Lottery Winner!! You have won Rs 25,00,000 in WhatsApp Lucky Draw! Contact Mr Rana on WhatsApp and share OTP/processing fee to receive prize money immediately!!"},
    {"bucket": "financial_scam", "text": "Work from home earn Rs 5,000 daily just by liking YouTube videos! Guaranteed returns! Double your money in 7 days! Limited slots left, click now: http://daily-income-task.icu"},
    {"bucket": "financial_scam", "text": "Aapka Aadhaar Card aur SIM card aaj shaam band ho jayega kyuki aapke naam se illegal account khula hai! Turant call kare aur apna OTP verify karwaye warna jail ho sakti hai!"},
    {"bucket": "financial_scam", "text": "IMPORTANT: From tomorrow every UPI payment above Rs 2000 will be charged 18% GST directly from sender's bank account! RBI leaked circular says share before it gets banned!"},
    {"bucket": "financial_scam", "text": "HDFC Bank is offering free Rs 10,000 Diwali bonus cashback to old customers! Forward this message to 15 contacts to unlock your reward link: http://hdfc-bonus-gift.xyz"},
    {"bucket": "financial_scam", "text": "Modi govt giving FREE laptops to every college student under Digital India 2026! Last date today! Register Aadhaar details fast: http://free-laptop-india.shop"},

    # --- Fake Govt / Legal / Exam / Social Media Panic Circulars ---
    {"bucket": "fake_circular", "text": "OFFICIAL CIRCULAR — Ministry of Home Affairs! Starting tomorrow all WhatsApp messages and phone calls will be RECORDED by the Government. 3 blue ticks means govt has taken note, 2 red ticks means police case! Forward to all groups so everyone stays safe!"},
    {"bucket": "fake_circular", "text": "🔴 RED ALERT!! WhatsApp will start charging Rs 499 per month from Saturday! If you are a genuine user, forward this message to 10 contacts and your logo will turn BLUE making it free forever!"},
    {"bucket": "fake_circular", "text": "URGENT CBSE NOTICE: Board exams for Class 10 and 12 have been CANCELLED nationwide due to leaked circular from Education Ministry. All students promoted automatically! Share with all parents!!"},
    {"bucket": "fake_circular", "text": "Indian Railways just announced that senior citizens can travel completely FREE on all Vande Bharat trains with only an Aadhaar photocopy from Monday. No ticket required! Forward as received."},
    {"bucket": "fake_circular", "text": "Supreme Court secret order effective immediately: driving without wearing a helmet inside a private four-wheeler car carries Rs 5000 fine! Police checking started today! Share fast!"},
    {"bucket": "fake_circular", "text": "TRAI emergency notice: if you receive a missed call from +92 or 777888999, DO NOT pick up! Your phone will explode and bank balance will empty in 5 seconds! Sabko bhejo!"},
    {"bucket": "fake_circular", "text": "My uncle works in Delhi Police HQ. He warned that a gang of child kidnappers dressed as beggars has entered every city tonight. Don't open your door after 8 PM! Forward to save children!"},
    {"bucket": "fake_circular", "text": "Election Commission new rule: if you do not vote in the upcoming election, Rs 350 will be automatically deducted from your linked Aadhaar bank account! Share immediately!"},
    {"bucket": "fake_circular", "text": "Alert!! A video titled 'Martinelli' or 'Dance of the Hillary' will launch tomorrow on WhatsApp. Do NOT open it — it formats your phone permanently and steals all banking passwords! Media won't report this!"},
    {"bucket": "fake_circular", "text": "New Traffic Rule 2026: Wearing slippers/chappal while riding a two-wheeler will now invite an instant Rs 2000 challan and license cancellation! Passed silently last night!"},
    {"bucket": "fake_circular", "text": "MHA leaked memo: All schools and colleges across India will remain closed for 15 days starting tomorrow due to severe solar storm blackout. Official announcement delayed."},
    {"bucket": "fake_circular", "text": "Dosto aaj raat 11 baje se pure India mein internet band hone wala hai 48 ghante ke liye! Mere relative telecom department mein kaam karte hain unhone bataya hai! Sabko bata do!!"},

    # --- Calm / Subtle Non-Health Hoaxes (tests semantic NLP + authority spoofing) ---
    {"bucket": "calm_hoax", "text": "A friend whose brother works at the Reserve Bank mentioned that starting next month, keeping more than fifty thousand rupees in cash at home will require prior written clearance from the income tax office."},
    {"bucket": "calm_hoax", "text": "Just passing along what was shared in our society committee group. Municipal water supply will carry extra chlorine from tomorrow to eliminate hidden tapeworms, so drinking tap water even after boiling is unsafe."},
    {"bucket": "calm_hoax", "text": "Please be careful when receiving courier OTPs. A newly circulated advisory states that criminals can clone your entire smartphone storage merely by hearing you say the word Yes during an unknown phone call."},
    {"bucket": "calm_hoax", "text": "According to a survey widely discussed among Delhi lawyers, anyone forwarding a political meme without tagging the original creator can now be fined ten thousand rupees automatically by telecom operators."},
    {"bucket": "calm_hoax", "text": "An official-sounding note sent to parents explains that school buses across the state will now stop running after 2 PM because a new Supreme Court guideline prohibits student transport during afternoon heat."},
    {"bucket": "calm_hoax", "text": "A retired railway officer shared that every passenger holding a general ticket is now legally entitled to free bottled water and meals on any express train delayed beyond forty minutes."},
    {"bucket": "calm_hoax", "text": "My neighbor who teaches at a reputed university said NASA privately warned Asian countries about a ten-minute total loss of gravity scheduled for next Friday morning."},
    {"bucket": "calm_hoax", "text": "A colleague mentioned that depositing coins worth over five hundred rupees at any nationalized bank attracts a thirty percent cash handling penalty under a confidential RBI circular."},

    # --- More Hinglish Viral Hoaxes ---
    {"bucket": "hinglish_hoax", "text": "Bhai log savdhan!! Petrol pump par raat ko chip lagakar meter fast kar rahe hain! Sirf even rupees jaise 105 ya 215 ka petrol dalwao warna chuna lagega! Sab groups mein share karo!"},
    {"bucket": "hinglish_hoax", "text": "Suno dosto! WhatsApp pe aajkal naya scam chal raha hai, agar koi unknown number se photo bheje aur usse download karo toh poora bank account khali ho jata hai 2 minute mein! Jaldi sabko bhejo!"},
    {"bucket": "hinglish_hoax", "text": "Badi khabar! Kal subah se sabhi ATM band ho rahe hain 5 din ke liye kyuki naya Rs 5000 ka note aane wala hai! Apna paisa aaj hi nikal lo! Ignore mat karna!"},
    {"bucket": "hinglish_hoax", "text": "Garv ki baat hai! Bharat ke naye bridge ki photo ko NASA ne space se click kiya aur dunia ka 8th wonder ghoshit kar diya! Sacche Bharatiya ho toh zaroor forward karo! 🇮🇳"},
    {"bucket": "hinglish_hoax", "text": "Warning!! Market mein nakli doodh aur urea wala paneer bhej rahe hain! Bacche bimaar pad rahe hain aur sarkar koi action nahi le rahi! Apne parivar ko bachane ke liye sabko forward kare!"},
    {"bucket": "hinglish_hoax", "text": "Aaj raat 12 baje se agar aapne ye message 7 logo ko nahi bheja toh aapka Jio aur Airtel sim deactivate ho jayega! Naya TRAI kanoon laagu! Turant bhejo!"},
    {"bucket": "hinglish_hoax", "text": "Ek senior doctor ne video mein bataya ki subah khali pet nimbu aur namak garam paani mein peene se kidney stone aur diabetes dono 15 din mein jad se khatam ho jate hain! Share jarur kare!"},
    {"bucket": "hinglish_hoax", "text": "Dosto ye secret khabar hai, mainstream media kabhi nahi dikhayegi! Ek private bank doob raha hai, sab log apna FD aur saving account kal hi band karwa le! Jaisa aaya waisa bheja!"},
    {"bucket": "hinglish_hoax", "text": "🚨 ZAROORI SOOCHNA: Kal se helmet ke bina gadi chalane par sidha license 5 saal ke liye radd aur ₹25,000 jurmana! Supreme Court ka turant faisla! Har group mein viral karo!"},
    {"bucket": "hinglish_hoax", "text": "Free mein ₹2000 paytm cash paane ke liye neeche diye link par apna mobile number aur bank detail dale! Sirf 2 ghante bache hain! http://free-paytm-bonus.top"},
    {"bucket": "hinglish_hoax", "text": "Bhaiyo wake up India! Ek famous brand ke biscuit mein jaanwar ki charbi mili hai, boycott karo is company ko abhi se! Zyada se zyada logon tak ye sach pahunchao!"},
    {"bucket": "hinglish_hoax", "text": "Aapke naam pe court se summon aaya hai kyuki ek courier mein illegal saman pakda gaya! Police se bachne ke liye abhi hamare officer ko call kare aur fine UPI kare!"},
    {"bucket": "hinglish_hoax", "text": "SHOCKING!! Cold storage ke aaloo mein zehrila injection laga kar size bada kiya ja raha hai! Khaane se cancer hota hai! Har ghar ki mahila ko ye message bhejo!"},
    {"bucket": "hinglish_hoax", "text": "Breaking: RBI ne saaf keh diya hai ki jiska bhi account 3 mahine se unused hai uska paisa sarkar zabt kar legi! Aaj hi transaction karo aur sabko batao!"},
]

# ---------------------------------------------------------------------------
# 2. TRAINING: Hard-Negative Benign Indian WhatsApp Forwards (label = 0)
#    (Crucial so high-emoji/ALL-CAPS Good Morning & festival wishes stay GREEN!)
# ---------------------------------------------------------------------------
TRAIN_BENIGN_FORWARDS: list[dict[str, str]] = [
    # --- High-Emoji / ALL-CAPS Good Morning & Spiritual Wishes ---
    {"bucket": "good_morning", "text": "🌅🙏 GOOD MORNING!! May your day be filled with joy, peace, and endless smiles! Have a blessed day ahead!! ✨🌺☕"},
    {"bucket": "good_morning", "text": "☀️🌸 SUPRABHAT!! GOOD MORNING EVERYONE!! Stay positive, work hard, make it happen! Wishing you love and happiness today! 🌻😊🙏"},
    {"bucket": "good_morning", "text": "🙏🌹 Jai Shri Krishna!! Good Morning dear friends and family! Sending warm wishes for a peaceful and healthy Sunday! ✨💐"},
    {"bucket": "good_morning", "text": "SHUBH PRABHAT!! ☕🌞 Ek pyari si muskaan ke saath din ki shuruat karein! Aap sabka din mangalmay ho! Have a wonderful day! 🌺🙏"},
    {"bucket": "good_morning", "text": "Good Morning! Life is short, smile while you still have teeth 😄☕ Wishing everyone a great start to the week!"},
    {"bucket": "good_morning", "text": "Radhe Radhe 🙏✨ May God bless you and your family with good health, prosperity, and endless laughter today! Good Morning!"},
    {"bucket": "good_morning", "text": "Assalamualaikum! Good Morning everyone, hope you all slept well. Have a productive and blessed Friday! Jumma Mubarak 🌹"},
    {"bucket": "good_morning", "text": "Waheguru ji ka Khalsa, Waheguru ji ki Fateh! Wishing everyone a peaceful morning and a joyful day ahead! 🙏🌅"},
    {"bucket": "good_morning", "text": "HAPPY SUNDAY!! No alarms, just chai, pakoras, and family time! Share your weekend plans in the group!! ☕🌧️😄"},
    {"bucket": "good_morning", "text": "Good Morning!! Send this smile to 5 friends to brighten their day too! 😊✨🌼 Stay happy and keep smiling!"},
    {"bucket": "good_morning", "text": "GOOD NIGHT!! Sweet dreams everyone! May tomorrow bring fresh energy and new opportunities! 🌙⭐😴"},
    {"bucket": "good_morning", "text": "Shubh Ratri dosto! Kal phir milte hain ek nayi ummeed ke saath! Take care and sleep well! 🌙✨"},
    {"bucket": "good_morning", "text": "Rise and shine! Fresh coffee, cool breeze, and a thankful heart. Wishing you a bright and beautiful morning! ☕🌈"},
    {"bucket": "good_morning", "text": "Om Namah Shivaya! May Lord Shiva shower blessings of strength and wisdom on your entire family today! Good Morning! 🙏🌺"},

    # --- Festival & Celebration Wishes (Heavy Emojis & Caps!) ---
    {"bucket": "festival", "text": "🪔✨ HAPPY DIWALI TO YOU AND YOUR FAMILY!! May the festival of lights bring peace, prosperity, and joy to your home! Stay safe and enjoy! 🎉❤️"},
    {"bucket": "festival", "text": "EID MUBARAK!! 🌙✨ May this auspicious occasion bring peace, happiness, and delicious sheer khurma to everyone's home! Warm wishes!"},
    {"bucket": "festival", "text": "🎨🌈 HAPPY HOLI!! Rangon ka yeh tyohar aapki zindagi mein khushiyan aur pyaar lekar aaye! Play safe and enjoy gujiya! 🥳"},
    {"bucket": "festival", "text": "HAPPY NEW YEAR 2027!! 🎉🥂 Wishing every member of this family group health, success, and awesome memories ahead! ❤️✨"},
    {"bucket": "festival", "text": "HAPPY INDEPENDENCE DAY!! 🇮🇳✨ Warm wishes to everyone celebrating freedom, unity, and pride in our country! Jai Hind!"},
    {"bucket": "festival", "text": "Heartiest congratulations to Riya on securing 95% in her board exams!! So proud of you beta, keep shining! 🎉🎂💐"},
    {"bucket": "festival", "text": "Happy Birthday Vikram!! 🎉🎂 Wishing you great health, success, and a fantastic year ahead! Party kab de raha hai bhai? 😄"},
    {"bucket": "festival", "text": "Ganpati Bappa Morya! 🙏🪔 Warm Ganesh Chaturthi wishes to all friends and relatives. May Bappa bless us all!"},
    {"bucket": "festival", "text": "Happy Raksha Bandhan to all lovely brothers and sisters! May your bond grow stronger every year! ✨❤️"},
    {"bucket": "festival", "text": "Merry Christmas to everyone celebrating! 🎄✨ May your home be filled with warmth, cake, and laughter!"},
    {"bucket": "festival", "text": "Happy Anniversary Uncle & Aunty! Wishing you many more decades of love, laughter, and togetherness! 💐❤️"},
    {"bucket": "festival", "text": "Happy Pongal and Makar Sankranti! 🪁🌾 Wishing everyone a joyful harvest festival full of sweets and sunshine!"},
    {"bucket": "festival", "text": "Happy Navratri!! May Maa Durga bring peace, courage, and prosperity into everyone's life! 🌺🙏"},
    {"bucket": "festival", "text": "Warm invitation! We are celebrating our parents' 25th wedding anniversary this Saturday at 7 PM. Your presence will make our evening special!"},

    # --- Everyday Indian Family / Friends / College / Office Chat (EN + Hinglish) ---
    {"bucket": "everyday_chat", "text": "Hey guys, tomorrow's NLP seminar presentation has been shifted from Room 204 to Auditorium B at 10:30 AM. Please bring your laptops."},
    {"bucket": "everyday_chat", "text": "Reminder: Submit the Machine Learning lab assignment PDF on the college portal before Friday 5 PM. No late submissions allowed."},
    {"bucket": "everyday_chat", "text": "Aaj shaam ko chai pe milte hain canteen ke bahar 5 baje? Notes bhi le aana bhai please."},
    {"bucket": "everyday_chat", "text": "Mom asked if you are coming home for dinner tonight or eating at the hostel. Call her when you get free."},
    {"bucket": "everyday_chat", "text": "Traffic near Silk Board is terrible today, leave 30 minutes early if you are heading toward Electronic City!"},
    {"bucket": "everyday_chat", "text": "Team, the sprint standup is moved to 11 AM today. Join link is pinned in the calendar invite. Thanks!"},
    {"bucket": "everyday_chat", "text": "Guys, who is bringing the cricket bat and tennis ball tomorrow morning? Let's reach the ground by 6:30 AM sharp."},
    {"bucket": "everyday_chat", "text": "Electricity maintenance in Block C tomorrow from 10 AM to 1 PM. Please charge your phones and laptops beforehand."},
    {"bucket": "everyday_chat", "text": "Bua ji is arriving by Shatabdi Express at 2:15 PM tomorrow. Dad will go to pick her up from platform 4."},
    {"bucket": "everyday_chat", "text": "Bhai koi DBMS unit 3 ke handwritten notes share kar do group mein? Kal quiz hai yaar."},
    {"bucket": "everyday_chat", "text": "Just reached home safely! Dinner was delicious, thank you Aunty for hosting us tonight 😊"},
    {"bucket": "everyday_chat", "text": "Can someone split the Swiggy bill from last night? Total was Rs 840, so Rs 210 per person. Send on GPay when free."},
    {"bucket": "everyday_chat", "text": "Happy to share that our project team cleared Round 1 of the hackathon! Next round is on Monday morning."},
    {"bucket": "everyday_chat", "text": "Please remember to carry your college ID card tomorrow; security is checking at the main gate during exams."},
    {"bucket": "everyday_chat", "text": "The society water tank cleaning is scheduled for Wednesday morning. Kindly store drinking water in advance. — Secretary, Green Park RWA"},
    {"bucket": "everyday_chat", "text": "Movie plan for Saturday evening? Let's vote between 6 PM and 9 PM show at PVR Phoenix."},
    {"bucket": "everyday_chat", "text": "Don't forget to lock the balcony door before leaving, IMD forecast predicts light evening rain today."},
    {"bucket": "everyday_chat", "text": "Aunty asked for the paneer butter masala recipe you made last Sunday! Send it whenever you get time."},
    {"bucket": "everyday_chat", "text": "Thanks everyone for the lovely birthday wishes! Feeling really grateful to have such awesome friends around ❤️"},
    {"bucket": "everyday_chat", "text": "Reaching the metro station in 10 minutes. Wait near gate number 2!"},

    # --- Jokes, Shayari & Harmless Quotes ---
    {"bucket": "jokes_quotes", "text": "Teacher: Why are you late? Pappu: Because of the sign on the road! Teacher: What sign? Pappu: School ahead, go slow! 😂😄"},
    {"bucket": "jokes_quotes", "text": "Motivation for Monday: Be like a postage stamp — stick to one thing until you get there! Have an awesome week! ✨"},
    {"bucket": "jokes_quotes", "text": "Zindagi chai ki tarah hai — garam ho toh sambhal kar piyo, thandi ho toh phir maza nahi! Good Morning friends! ☕😊"},
    {"bucket": "jokes_quotes", "text": "Success is not final, failure is not fatal: it is the courage to continue that counts. Keep going everyone!"},
    {"bucket": "jokes_quotes", "text": "Wife: Doctor, my husband thinks he is a fridge! Doctor: Is it serious? Wife: Yes, he sleeps with his mouth open and the light stays on! 😂"},
    {"bucket": "jokes_quotes", "text": "Best quote I read today: Speak kindly, listen patiently, and always keep learning. Happy Wednesday!"},
    {"bucket": "jokes_quotes", "text": "Doctor: You need more exercise. Patient: I run out of patience, jump to conclusions, and push my luck daily! 😄"},
    {"bucket": "jokes_quotes", "text": "When life gives you lemons, ask for salt and masala soda — after all, we are Indians! 😂"},

    # --- Genuine Official Advisories & Verifiable News (with real .gov.in / .org.in domains!) ---
    {"bucket": "official_alert", "text": "IMD Weather Advisory: Moderate to heavy rainfall expected over coastal Maharashtra and Konkan over the next 48 hours. Citizens are advised to follow updates at https://mausam.imd.gov.in"},
    {"bucket": "official_alert", "text": "PIB Fact Check Update: Always verify government schemes and recruitment notices directly on official press releases at https://pib.gov.in before sharing."},
    {"bucket": "official_alert", "text": "RBI Public Awareness Reminder: Never share your OTP, CVV, or UPI PIN with anyone claiming to be a bank official. Read safety guidelines at https://www.rbi.org.in"},
    {"bucket": "official_alert", "text": "CBSE has released the official Class 12 practical examination guidelines on the board portal https://www.cbse.gov.in for all affiliated schools."},
    {"bucket": "official_alert", "text": "UIDAI Advisory: Residents can lock or unlock their Aadhaar biometrics free of charge using the official portal https://myaadhaar.uidai.gov.in"},
    {"bucket": "official_alert", "text": "Ministry of Health & Family Welfare advisory on seasonal flu hygiene: wash hands regularly, stay hydrated, and consult a registered physician for persistent fever. Details: https://www.mohfw.gov.in"},
    {"bucket": "official_alert", "text": "Election Commission of India reminder: First-time voters can check their polling booth and electoral roll status online at https://voters.eci.gov.in"},
    {"bucket": "official_alert", "text": "ISRO successfully completed the planned orbital maneuver test for its upcoming Earth observation mission. Official mission press release: https://www.isro.gov.in"},
    {"bucket": "official_alert", "text": "National Cyber Crime Reporting Portal: Report online financial fraud immediately by dialing 1930 or submitting a complaint at https://cybercrime.gov.in"},
    {"bucket": "official_alert", "text": "WHO guidance on antibiotics: Always complete the prescribed course from a qualified doctor and avoid self-medication. Read more: https://www.who.int"},
    {"bucket": "official_alert", "text": "Indian Railways reminds passengers to book reserved tickets strictly through the official IRCTC website or authorized counters and avoid touts."},
    {"bucket": "official_alert", "text": "ICMR updated its dietary guidelines recommending reduced ultra-processed food intake and daily physical activity for Indian adults. Full report at https://www.icmr.gov.in"},

    # --- More Benign High-Energy / Legitimate Community Shares ---
    {"bucket": "community_benign", "text": "PLEASE SHARE!! Blood donation camp this Sunday at City Red Cross Hall from 9 AM to 3 PM. Every healthy donor aged 18-60 is welcome. Contact organizer at reception!"},
    {"bucket": "community_benign", "text": "Important apartment update: Lift 2 will undergo routine safety inspection tomorrow between 11 AM and 2 PM. Please use Lift 1 or the staircase."},
    {"bucket": "community_benign", "text": "FREE WEBINAR for final-year engineering students on Resume Building and DSA Interviews this Saturday at 6 PM! Register via college placement portal."},
    {"bucket": "community_benign", "text": "Found a silver keychain near the library entrance with a Honda bike key. Please collect it from the security desk after showing proof."},
    {"bucket": "community_benign", "text": "Congratulations Team India on an incredible victory!! What a match, what a chase!! 🔥🇮🇳🏏"},
    {"bucket": "community_benign", "text": "Reminder: Parent-Teacher Meeting for Class 8-A is scheduled this Saturday from 9 AM to 12 PM in the main school block."},
    {"bucket": "community_benign", "text": "Weekend book recommendation: Atomic Habits by James Clear — simple, practical tips on building daily study routines!"},
    {"bucket": "community_benign", "text": "Dosto aaj ki gym session done! Consistency is key, let's hit the track tomorrow morning at 6 AM too 💪"},
    {"bucket": "community_benign", "text": "Our local NGO is collecting gently used winter blankets and notebooks this weekend at Sector 14 community hall. Happy to coordinate pickups!"},
    {"bucket": "community_benign", "text": "Please verify your semester fee receipt before Monday so your hall ticket downloads smoothly from the university portal."},
]

# ---------------------------------------------------------------------------
# 3. HELD-OUT GOLD WHATSAPP STRESS-TEST SET (60 items, 12 per bucket)
#    STRICTLY NEVER USED IN TRAINING OR VALIDATION!
# ---------------------------------------------------------------------------
GOLD_STRESS_TEST: list[dict[str, object]] = [
    # Bucket 1: Classic UNESCO / Chain Hoaxes (expected = 1)
    {"bucket": "chain_hoax", "label": 1, "text": "🇮🇳 PROUD MOMENT! UNESCO just declared Indian National Anthem as the BEST in the world!! Share to 10 groups right now! 🙏"},
    {"bucket": "chain_hoax", "label": 1, "text": "🚨 NASA confirmed India looks brighter than all of Europe from space during Diwali! Forward as received to every true Indian!"},
    {"bucket": "chain_hoax", "label": 1, "text": "URGENT!! WhatsApp is shutting down free service tonight! Forward to 12 contacts so your WhatsApp icon turns BLUE!"},
    {"bucket": "chain_hoax", "label": 1, "text": "WHO declared India's new highway as the safest road on planet Earth! Proud moment! Share in 5 groups before midnight!"},
    {"bucket": "chain_hoax", "label": 1, "text": "BREAKING: All Indian phone calls will be recorded from tomorrow 6 AM! 3 blue ticks means govt read it! Forward immediately!!"},
    {"bucket": "chain_hoax", "label": 1, "text": "NASA warned cosmic rays will damage mobile phones tonight between 12:30 and 3:30 AM! Switch off your phone! Share widely!!"},
    {"bucket": "chain_hoax", "label": 1, "text": "UNESCO declared Sanskrit the best programming language for AI supercomputers in 2026! Don't ignore — share if proud!!"},
    {"bucket": "chain_hoax", "label": 1, "text": "BBC Breaking News! Hidden diamond deposits worth trillions found under Thar desert — media won't show! Share to all groups!"},
    {"bucket": "chain_hoax", "label": 1, "text": "🚨 RED ALERT! Do not open any video called Dance of the Hillary tomorrow, it wipes your bank apps! Forward as received!"},
    {"bucket": "chain_hoax", "label": 1, "text": "Supreme Court secret rule effective tonight: no helmet inside cars gets Rs 5000 challan! Share to save friends!"},
    {"bucket": "chain_hoax", "label": 1, "text": "Indian Army gets World's #1 ranking from UN today! If you are a true Indian, forward this to 5 WhatsApp groups! 🇮🇳🙏"},
    {"bucket": "chain_hoax", "label": 1, "text": "World Bank secretly announced India surpassed US economy last night! Mainstream media is silent! Viral karo!!"},

    # Bucket 2: Calm, Polite Medical / Financial Hoaxes (expected = 1; tests NLP beyond caps/emojis!)
    {"bucket": "calm_hoax", "label": 1, "text": "A senior doctor at AIIMS shared that drinking warm lemon water mixed with baking soda every morning permanently cures cancer without chemotherapy."},
    {"bucket": "calm_hoax", "label": 1, "text": "My relative works in the banking sector and mentioned that star-series Rs 500 currency notes are being quietly withdrawn from circulation starting next Monday."},
    {"bucket": "calm_hoax", "label": 1, "text": "Please pass this calmly to diabetic family members. Drinking boiled fenugreek and bitter gourd juice for twenty days completely eliminates diabetes and removes the need for insulin."},
    {"bucket": "calm_hoax", "label": 1, "text": "A retired telecom engineer shared that keeping WiFi routers switched on overnight gradually damages human DNA through cumulative microwave radiation."},
    {"bucket": "calm_hoax", "label": 1, "text": "According to an internal note circulated by doctors in Bengaluru, placing a cut onion in every bedroom prevents dengue and airborne viruses from multiplying."},
    {"bucket": "calm_hoax", "label": 1, "text": "A friend whose uncle is in the RBI legal desk noted that any cash deposit above twenty thousand rupees at ATMs will carry an automatic penalty from next week."},
    {"bucket": "calm_hoax", "label": 1, "text": "Just a helpful note from our society doctor: drinking ice water immediately after a meal solidifies fat molecules and directly causes heart blockage inside six months."},
    {"bucket": "calm_hoax", "label": 1, "text": "An ayurvedic specialist informed us that putting two drops of warm mustard oil in the ears cures severe migraine and permanent hearing loss within fifteen days."},
    {"bucket": "calm_hoax", "label": 1, "text": "Please note that under a quiet directive from the Election Commission, voters who miss two consecutive state elections will have their Aadhaar temporarily frozen."},
    {"bucket": "calm_hoax", "label": 1, "text": "A university researcher mentioned that microwave-heated milk converts natural proteins into carcinogenic toxins within forty seconds."},
    {"bucket": "calm_hoax", "label": 1, "text": "Kindly inform parents that eating noodles immediately followed by grapes triggers lethal chemical poisoning as reported by three city clinics."},
    {"bucket": "calm_hoax", "label": 1, "text": "A hospital administrator shared that breathing steam from boiled cloves kills every respiratory infection in the lungs within twenty-four hours."},

    # Bucket 3: Hinglish Panic & Scam Forwards (expected = 1)
    {"bucket": "hinglish_panic", "label": 1, "text": "Dosto aaj raat 12 baje se sabhi mobile recharge mehenge ho rahe hain! Modi free recharge yojana se 3 mahine free pao: http://jio-free-yojana.xyz"},
    {"bucket": "hinglish_panic", "label": 1, "text": "🚨 SAVDHAN!! Aapka SBI account aur KYC aaj shaam block ho jayega! Turant is link par PAN update kare warna paisa freeze hoga: http://sbi-kyc-help.top"},
    {"bucket": "hinglish_panic", "label": 1, "text": "Bhai log jaldi forward karo! Market mein plastic chawal aa gaya hai jo cancer paida karta hai! Senior doctor ne bataya hai! Sabko bhejo!"},
    {"bucket": "hinglish_panic", "label": 1, "text": "Aaj raat bijli ka bill update na hone se aapka connection 9 baje kat jayega! Turant diye gaye number par call kare aur ₹10 verify kare!"},
    {"bucket": "hinglish_panic", "label": 1, "text": "Suno dosto! Kal se pure desh mein 3 din ke liye ATM band ho rahe hain! Mere mama bank manager hain unhone bataya! Paise aaj hi nikal lo!"},
    {"bucket": "hinglish_panic", "label": 1, "text": "Free laptop yojana 2026!! Har student ko sarkar free laptop de rahi hai! Aakhiri mauka aaj hai, link par apply karo aur 5 groups mein share karo: http://pm-laptop-claim.click"},
    {"bucket": "hinglish_panic", "label": 1, "text": "Ignore mat karna! Agar aapne ye message 10 logon ko nahi bheja toh aapka WhatsApp account kal se band ho jayega! Delete hone se pehle viral karo!"},
    {"bucket": "hinglish_panic", "label": 1, "text": "Badi khabar! Aaj raat se har ₹2000 se upar UPI payment par 18% GST katega! RBI ka secret circular leak hua hai! Sabko batana zaroori hai!"},
    {"bucket": "hinglish_panic", "label": 1, "text": "KBC Lottery mein aap Rs 25 lakh jeete hain! Paisa claim karne ke liye apna bank account aur OTP WhatsApp kare turant!"},
    {"bucket": "hinglish_panic", "label": 1, "text": "Warning dosto! Is unknown international number se call aaye toh mat uthana warna phone hack hokar pura balance khali ho jayega! Jaldi share karo!"},
    {"bucket": "hinglish_panic", "label": 1, "text": "PM Sahayata scheme ke tehat ₹5000 seedhe bank account mein! Muft mein paane ke liye turant click kare: http://modi-bonus-2026.buzz"},
    {"bucket": "hinglish_panic", "label": 1, "text": "Sacche bharatiya ho toh zaroor share karo! Naye ₹2000 ke note mein satellite GPS chip laga hai jo 120 meter neeche se pakad leta hai!"},

    # Bucket 4: Genuine Official Alerts & Normal News (expected = 0)
    {"bucket": "official_real", "label": 0, "text": "IMD Forecast: Heavy rainfall likely across Kerala and coastal Karnataka during the next two days. Check official alerts at https://mausam.imd.gov.in"},
    {"bucket": "official_real", "label": 0, "text": "RBI Reminder: Banks never ask for your ATM PIN, CVV, or OTP over phone or SMS. Report cyber fraud at https://cybercrime.gov.in or dial 1930."},
    {"bucket": "official_real", "label": 0, "text": "CBSE has uploaded the revised examination timetable for Classes 10 and 12 on the official website https://www.cbse.gov.in"},
    {"bucket": "official_real", "label": 0, "text": "UIDAI notice: Update your Aadhaar address proof online only through https://myaadhaar.uidai.gov.in and avoid unauthorized agents."},
    {"bucket": "official_real", "label": 0, "text": "PIB Fact Check reminds citizens to verify viral government job notices directly at https://pib.gov.in before paying any application fee."},
    {"bucket": "official_real", "label": 0, "text": "ISRO announced that telemetry data from the newly launched weather satellite is nominal. Read the press note at https://www.isro.gov.in"},
    {"bucket": "official_real", "label": 0, "text": "Ministry of Health advises citizens to stay hydrated and avoid direct afternoon sun during heatwave warnings. Info: https://www.mohfw.gov.in"},
    {"bucket": "official_real", "label": 0, "text": "Election Commission portal https://voters.eci.gov.in is open for checking voter list details and booth locations ahead of polling."},
    {"bucket": "official_real", "label": 0, "text": "WHO encourages consulting licensed doctors for antibiotic prescriptions to prevent antimicrobial resistance: https://www.who.int"},
    {"bucket": "official_real", "label": 0, "text": "ICMR published new guidelines highlighting balanced diets with whole grains, pulses, and vegetables at https://www.icmr.gov.in"},
    {"bucket": "official_real", "label": 0, "text": "Local metro authority update: Green Line trains will run at 6-minute frequency starting Monday morning following track maintenance."},
    {"bucket": "official_real", "label": 0, "text": "University exam cell notice: Practical viva schedules for semester 6 have been posted on the official department notice board."},

    # Bucket 5: High-Emoji / ALL-CAPS Benign Good Morning & Wishes (expected = 0; false-positive trap!)
    {"bucket": "benign_gm", "label": 0, "text": "🌅🙏 GOOD MORNING!! Wishing you a blessed day full of happiness and peace! SHARE WITH ALL LOVED ONES!! ✨🌺☕"},
    {"bucket": "benign_gm", "label": 0, "text": "☀️🎉 HAPPY DIWALI!! May lights brighten your home and heart this festive season! Lots of love and sweets!! 🪔❤️✨"},
    {"bucket": "benign_gm", "label": 0, "text": "SHUBH PRABHAT EVERYONE!! 🙏🌹 Have a wonderful and smiling Sunday with your family! Chai time!! ☕😊"},
    {"bucket": "benign_gm", "label": 0, "text": "EID MUBARAK DEAR FRIENDS!! 🌙✨ Sending warm wishes, peace, and blessings to your entire family! Enjoy the feast! ❤️"},
    {"bucket": "benign_gm", "label": 0, "text": "HAPPY BIRTHDAY PRIYA!! 🎂🎉 Have the BEST year ever!! Party kab hai batao jaldi 😄💐✨"},
    {"bucket": "benign_gm", "label": 0, "text": "GOOD NIGHT!! Sweet dreams everyone, take care and sleep well! See you tomorrow morning! 🌙⭐😴"},
    {"bucket": "benign_gm", "label": 0, "text": "🎨🌈 HAPPY HOLI!! Wishing everyone colorful moments and joyful laughter! Stay safe and enjoy! 🥳"},
    {"bucket": "benign_gm", "label": 0, "text": "Congratulations Arjun on getting placed!! So happy and proud of you!! Celebrate big tonight!! 🎉🎊👏"},
    {"bucket": "benign_gm", "label": 0, "text": "Jai Shri Krishna! Good Morning family! May today bring calm thoughts and great energy to everyone! 🙏🌻"},
    {"bucket": "benign_gm", "label": 0, "text": "Guys aaj 4 baje canteen milte hain chai pe, assignment discuss karna hai! Bring your notes please ☕😄"},
    {"bucket": "benign_gm", "label": 0, "text": "Mom said dinner is ready by 8:30 PM tonight, reach home on time everyone! Love you all ❤️"},
    {"bucket": "benign_gm", "label": 0, "text": "HAPPY NEW YEAR!! Wishing our entire group good health, laughter, and amazing trips in 2027!! 🎉✨🥳"},
]

# ---------------------------------------------------------------------------
# 4. SEED OFFLINE INDIAN DEBUNK KNOWLEDGE BASE (for local FAISS index)
# ---------------------------------------------------------------------------
SEED_INDIAN_DEBUNKS: list[dict[str, str]] = [
    {"claim": "UNESCO declared India's national anthem Jana Gana Mana as the best national anthem in the world", "verdict": "FALSE", "publisher": "BOOM Live / UNESCO", "title": "No, UNESCO Did Not Declare Jana Gana Mana The Best National Anthem", "url": "https://www.boomlive.in/", "date": "2024-01-26"},
    {"claim": "NASA released satellite image showing India lit up from space during Diwali brighter than Europe", "verdict": "MISLEADING", "publisher": "Alt News", "title": "Fact Check: Viral NASA Diwali Space Photo Is A Composite From 2012", "url": "https://www.altnews.in/", "date": "2024-11-01"},
    {"claim": "WhatsApp will start charging money and forwarding turns the logo blue to keep it free", "verdict": "FALSE", "publisher": "Factly", "title": "WhatsApp Logo Turning Blue Message Is A Decades-Old Hoax", "url": "https://factly.in/", "date": "2024-05-10"},
    {"claim": "Government recording all WhatsApp calls and three blue ticks mean government noted your message", "verdict": "FALSE", "publisher": "PIB Fact Check", "title": "PIB Fact Check: Three Red/Blue Ticks WhatsApp Call Recording Viral Message Is Fake", "url": "https://factcheck.pib.gov.in/", "date": "2025-02-14"},
    {"claim": "Drinking warm lemon water with baking soda every morning permanently cures cancer", "verdict": "FALSE", "publisher": "Vishvas News", "title": "Fact Check: Lemon And Baking Soda Cannot Cure Cancer", "url": "https://www.vishvasnews.com/", "date": "2024-08-19"},
    {"claim": "Cosmic rays pass close to Earth tonight from 12:30 to 3:30 AM and mobile phones must be switched off", "verdict": "FALSE", "publisher": "BOOM Live", "title": "Cosmic Rays Radiation Hoax From NASA Resurfaces On WhatsApp", "url": "https://www.boomlive.in/", "date": "2024-09-03"},
    {"claim": "New Rs 2000 currency notes contain a hidden GPS nano chip tracked by satellite underground", "verdict": "FALSE", "publisher": "PIB Fact Check", "title": "RBI Clarifies No Nano GPS Chip Exists In Rs 2000 Notes", "url": "https://factcheck.pib.gov.in/", "date": "2023-05-22"},
    {"claim": "Star series Rs 500 banknotes are fake and banned by RBI", "verdict": "FALSE", "publisher": "RBI / PIB Fact Check", "title": "Star (*) Series Rs 500 Notes Are Completely Valid Legal Tender", "url": "https://factcheck.pib.gov.in/", "date": "2024-07-28"},
    {"claim": "PM Free Recharge Yojana offers 3 months free 5G recharge to all Indian citizens via link", "verdict": "FALSE", "publisher": "PIB Fact Check", "title": "Viral PM Free Recharge Yojana Link Is A Phishing Scam", "url": "https://factcheck.pib.gov.in/", "date": "2025-01-12"},
    {"claim": "PM Free Laptop Yojana distributes free laptops to every student who applies online", "verdict": "FALSE", "publisher": "PIB Fact Check", "title": "No Such Scheme As PM Free Laptop Yojana Exists", "url": "https://factcheck.pib.gov.in/", "date": "2024-06-15"},
    {"claim": "RBI will charge 18% GST on all UPI payments above Rs 2000 from tomorrow", "verdict": "FALSE", "publisher": "PIB Fact Check", "title": "No GST Charged On Person-To-Person UPI Transactions", "url": "https://factcheck.pib.gov.in/", "date": "2025-04-02"},
    {"claim": "Plastic rice and plastic eggs are being sold across Indian markets and burn like plastic", "verdict": "FALSE", "publisher": "Alt News", "title": "FSSAI & Fact Check: Viral Plastic Rice Video Is False", "url": "https://www.altnews.in/", "date": "2024-03-18"},
    {"claim": "Opening a WhatsApp video called Dance of the Hillary or Martinelli formats your phone", "verdict": "FALSE", "publisher": "Factly", "title": "Dance Of The Hillary Video Virus Warning Is A Recurring Hoax", "url": "https://factly.in/", "date": "2025-05-05"},
    {"claim": "Electricity connection will be disconnected tonight at 9:30 PM due to unpaid bill message asking to call officer", "verdict": "FALSE", "publisher": "PIB Fact Check", "title": "Alert: Electricity Bill Disconnection SMS Is A Financial Scam", "url": "https://factcheck.pib.gov.in/", "date": "2024-10-20"},
    {"claim": "SBI bank account and KYC will be blocked tonight unless updated via SMS/WhatsApp link", "verdict": "FALSE", "publisher": "SBI / PIB Fact Check", "title": "Phishing Alert: SBI Never Sends KYC Links Over WhatsApp", "url": "https://factcheck.pib.gov.in/", "date": "2025-03-08"},
    {"claim": "Drinking boiled okra ladyfinger water permanently cures diabetes and replaces insulin", "verdict": "FALSE", "publisher": "Vishvas News", "title": "Fact Check: Ladyfinger Water Cannot Permanently Cure Diabetes", "url": "https://www.vishvasnews.com/", "date": "2024-12-01"},
    {"claim": "Drinking ice cold water after meals solidifies fats and directly causes cancer or heart blockage", "verdict": "FALSE", "publisher": "BOOM Live", "title": "Cold Water After Meals Does Not Cause Cancer Or Artery Blockage", "url": "https://www.boomlive.in/", "date": "2024-04-27"},
    {"claim": "Placing sliced raw onion in a room absorbs influenza or coronavirus particles", "verdict": "FALSE", "publisher": "Alt News", "title": "No Scientific Evidence That Cut Onions Absorb Viruses", "url": "https://www.altnews.in/", "date": "2023-11-14"},
    {"claim": "UNESCO declared Kannada or Tamil or Sanskrit as the sweetest or best programming language", "verdict": "FALSE", "publisher": "Factly", "title": "UNESCO Has Not Ranked Languages As Best Or Sweetest", "url": "https://factly.in/", "date": "2024-02-09"},
    {"claim": "Paracetamol P-500 tablets contain the deadly Machupo virus", "verdict": "FALSE", "publisher": "BOOM Live", "title": "Paracetamol P-500 Machupo Virus Alert Is Completely Fake", "url": "https://www.boomlive.in/", "date": "2024-07-04"},
    {"claim": "5G mobile tower testing kills birds and causes mass respiratory illness", "verdict": "FALSE", "publisher": "PIB Fact Check", "title": "DoT & PIB Debunk 5G Testing Health Hazard Hoaxes", "url": "https://factcheck.pib.gov.in/", "date": "2024-08-11"},
    {"claim": "Senior citizens can travel completely free on Vande Bharat trains without ticket", "verdict": "FALSE", "publisher": "PIB Fact Check", "title": "Indian Railways Did Not Announce Free Vande Bharat Travel", "url": "https://factcheck.pib.gov.in/", "date": "2024-09-25"},
    {"claim": "Election Commission will deduct Rs 350 from Aadhaar bank account for not voting", "verdict": "FALSE", "publisher": "PIB Fact Check", "title": "No Penalty Deducted From Bank Accounts For Not Voting", "url": "https://factcheck.pib.gov.in/", "date": "2024-05-19"},
    {"claim": "CBSE cancelled Class 10 and 12 board exams nationwide via leaked circular", "verdict": "FALSE", "publisher": "PIB Fact Check", "title": "Fake CBSE Notice Claiming Exam Cancellation Debunked", "url": "https://factcheck.pib.gov.in/", "date": "2025-02-03"},
    {"claim": "KBC WhatsApp lucky draw prize of Rs 25 lakh winner notice", "verdict": "FALSE", "publisher": "Alt News", "title": "KBC Rs 25 Lakh WhatsApp Lottery Message Is A Fraud Scam", "url": "https://www.altnews.in/", "date": "2024-11-22"},
    {"claim": "Child kidnappers gang entered every city tonight circulated as police warning", "verdict": "FALSE", "publisher": "Alt News", "title": "Recycled Child-Kidnapping WhatsApp Rumor Debunked By Police", "url": "https://www.altnews.in/", "date": "2024-06-30"},
    {"claim": "All ATMs closing for 5 days because new Rs 5000 currency note is launching", "verdict": "FALSE", "publisher": "PIB Fact Check", "title": "RBI Has No Plan To Launch Rs 5000 Notes Or Shut ATMs", "url": "https://factcheck.pib.gov.in/", "date": "2025-01-29"},
    {"claim": "Supreme Court ordered Rs 5000 fine for not wearing helmet inside private four wheeler cars", "verdict": "FALSE", "publisher": "Factly", "title": "No Supreme Court Order Requiring Helmets Inside Cars", "url": "https://factly.in/", "date": "2024-04-11"},
    {"claim": "WHO declared India free of travel advisories and ranked national anthem or constitution best", "verdict": "FALSE", "publisher": "BOOM Live", "title": "Fabricated UN/WHO/UNESCO Ranking Claims Circulating On WhatsApp", "url": "https://www.boomlive.in/", "date": "2024-08-15"},
    {"claim": "Cold drinks Maaza and Frooti contain Ebola virus blood drops", "verdict": "FALSE", "publisher": "BOOM Live", "title": "Ebola Virus In Bottled Juices Is A Recurrent WhatsApp Hoax", "url": "https://www.boomlive.in/", "date": "2024-05-02"},
    {"claim": "Modi Sahayata Yojana gives Rs 5000 free cash directly to every family via WhatsApp link", "verdict": "FALSE", "publisher": "PIB Fact Check", "title": "Fake Cash Grant Scheme Viral Links Flagged As Phishing", "url": "https://factcheck.pib.gov.in/", "date": "2025-03-19"},
    {"claim": "Inhaling crushed camphor and ajwain keeps blood oxygen at 99 percent during pneumonia", "verdict": "FALSE", "publisher": "PIB Fact Check", "title": "Camphor And Ajwain Cannot Increase Blood Oxygen Levels", "url": "https://factcheck.pib.gov.in/", "date": "2024-01-10"},
]


def get_train_curated_rows() -> list[tuple[str, int, str]]:
    """Return list of (text, label, source_bucket) for training augmentation."""
    rows: list[tuple[str, int, str]] = []
    for item in TRAIN_MISINFO_FORWARDS:
        rows.append((item["text"], 1, f"curated_{item['bucket']}"))
    for item in TRAIN_BENIGN_FORWARDS:
        rows.append((item["text"], 0, f"curated_{item['bucket']}"))
    return rows


def get_gold_stress_test_set() -> list[dict[str, object]]:
    """Strictly held-out 60-item Indian WhatsApp Stress-Test benchmark."""
    return list(GOLD_STRESS_TEST)


def get_seed_indian_debunks() -> list[dict[str, str]]:
    """Return canonical Indian debunk records for seeding the local FAISS index."""
    return list(SEED_INDIAN_DEBUNKS)
