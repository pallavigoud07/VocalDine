"""VocalDine - Speak. Connect. Dine.  Flask backend + SQLite + local rule-based order parser."""
import os, re, sqlite3
from flask import Flask, jsonify, render_template, request

app = Flask(__name__)
DB_PATH = os.environ.get("DB_PATH", os.path.join(os.path.dirname(__file__), "data", "vocaldine.db"))
STATUSES = ["Pending", "Preparing", "Ready", "Completed"]

# ---------- Menu & language dictionaries (local keyword matching, no AI model) ----------
MENU = [
 {"id": 1, "name": "Masala Dosa", "price": 80, "cat": "Breakfast", "emoji": "🌯", "desc": "Crispy crepe with spiced potato filling", "opts": ["spicy", "less_spicy"],
  "names": {"te": "మసాలా దోస", "hi": "मसाला डोसा"},
  "alias": ["masala dosa", "masala dosai", "మసాలా దోస", "మసాలా దోసె", "मसाला डोसा", "मसाला दोसा"]},
 {"id": 2, "name": "Plain Dosa", "price": 60, "cat": "Breakfast", "emoji": "🥞", "desc": "Golden, crisp rice-lentil crepe", "opts": ["spicy", "less_spicy"],
  "names": {"te": "ప్లెయిన్ దోస", "hi": "प्लेन डोसा"},
  "alias": ["plain dosa", "plain dosai", "dosa", "dosai", "ప్లెయిన్ దోస", "ప్లెయిన్ దోసె", "దోస", "దోసె", "प्लेन डोसा", "डोसा", "दोसा"]},
 {"id": 3, "name": "Idli", "price": 40, "cat": "Breakfast", "emoji": "🍘", "desc": "Soft steamed rice cakes with chutney", "opts": [],
  "names": {"te": "ఇడ్లీ", "hi": "इडली"},
  "alias": ["idli", "idly", "idlis", "ఇడ్లీ", "ఇడ్లి", "इडली", "इडल"]},
 {"id": 4, "name": "Veg Biryani", "price": 150, "cat": "Mains", "emoji": "🍛", "desc": "Fragrant basmati rice with garden vegetables", "opts": ["spicy", "less_spicy"],
  "names": {"te": "వెజ్ బిర్యానీ", "hi": "वेज बिरयानी"},
  "alias": ["veg biryani", "vegetable biryani", "biryani", "biriyani", "వెజ్ బిర్యానీ", "బిర్యానీ", "वेज बिरयानी", "बिरयानी", "बिर्यानी"]},
 {"id": 5, "name": "Paneer Butter Masala", "price": 180, "cat": "Mains", "emoji": "🍲", "desc": "Creamy tomato gravy with soft paneer", "opts": ["spicy", "less_spicy"],
  "names": {"te": "పనీర్ బటర్ మసాలా", "hi": "पनीर बटर मसाला"},
  "alias": ["paneer butter masala", "butter paneer", "paneer", "పనీర్ బటర్ మసాలా", "పనీర్", "पनीर बटर मसाला", "पनीर"]},
 {"id": 6, "name": "Veg Fried Rice", "price": 120, "cat": "Mains", "emoji": "🍚", "desc": "Wok-tossed rice with crunchy vegetables", "opts": ["spicy", "less_spicy"],
  "names": {"te": "వెజ్ ఫ్రైడ్ రైస్", "hi": "वेज फ्राइड राइस"},
  "alias": ["veg fried rice", "fried rice", "వెజ్ ఫ్రైడ్ రైస్", "ఫ్రైడ్ రైస్", "वेज फ्राइड राइस", "फ्राइड राइस"]},
 {"id": 7, "name": "Cold Coffee", "price": 70, "cat": "Beverages", "emoji": "🧋", "desc": "Chilled, creamy blended coffee", "opts": ["no_sugar", "no_ice"],
  "names": {"te": "కోల్డ్ కాఫీ", "hi": "कोल्ड कॉफी"},
  "alias": ["cold coffee", "coffee", "కోల్డ్ కాఫీ", "కాఫీ", "कोल्ड कॉफी", "कोल्ड कॉफ़ी", "कॉफी"]},
 {"id": 8, "name": "Mango Juice", "price": 50, "cat": "Beverages", "emoji": "🥭", "desc": "Fresh, sweet Alphonso mango juice", "opts": ["no_sugar", "no_ice"],
  "names": {"te": "మ్యాంగో జ్యూస్", "hi": "मैंगो जूस"},
  "alias": ["mango juice", "mango", "juice", "మ్యాంగో జ్యూస్", "మామిడి రసం", "మామిడి", "मैंगो जूस", "आम का जूस", "आम रस", "जूस"]},
]
OPTS = {1: ["spicy", "extra_onions", "extra_chutney", "no_onions", "less_spicy", "extra_sambar", "extra_crispy", "less_oil"],
        2: ["spicy", "extra_chutney", "extra_sambar", "less_spicy", "extra_crispy", "less_oil"],
        3: ["extra_chutney", "extra_sambar"],
        4: ["spicy", "extra_onions", "no_onions", "less_spicy", "no_garlic", "less_oil"],
        5: ["spicy", "extra_butter", "extra_cheese", "less_spicy", "no_onions", "no_garlic"],
        6: ["spicy", "extra_onions", "no_onions", "less_spicy", "no_garlic", "less_oil"],
        7: ["extra_sugar", "no_sugar", "no_ice", "less_sugar", "extra_ice"], 8: ["extra_sugar", "no_sugar", "no_ice", "less_sugar", "extra_ice"]}
for _m in MENU: _m["opts"] = OPTS[_m["id"]]

# Candidate Wikimedia Commons photo names per dish (tried in order; local static/images/<slug>.jpg is tried first)
IMAGES = {
 1: ["Masala dosa 01.jpg", "A plate of South Indian Masala Dosa.jpg", "Dosa Classic.jpg"],
 2: ["Dosa Classic.jpg", "Dosa 2.jpg", "Plain Dosa & Vada.jpg"],
 3: ["Idli Sambar.JPG", "Idli sambar.jpg", "Idli.jpg", "Idly.jpg"],
 4: ["Veg Biryani.jpg", "Vegetable biryani.jpg", "Veg biryani.jpg", "Hyderabadi Biryani.jpg"],
 5: ["Paneer Butter Masala.jpg", "Paneer butter masala.jpg", "Paneer Makhani.jpg"],
 6: ["Vegetable fried rice.jpg", "Veg Fried Rice.jpg", "Fried rice.jpg"],
 7: ["Iced coffee.jpg", "Cold coffee.jpg", "Iced Coffee.jpg"],
 8: ["Mango juice.jpg", "Mango Juice.jpg", "Mangojuice.jpg"],
}
def slug(item): return item["name"].lower().replace(" ", "_")
def commons_urls(item):
    from urllib.parse import quote
    return [f"https://commons.wikimedia.org/wiki/Special:FilePath/{quote(f)}?width=640" for f in IMAGES[item["id"]]]
def image_urls(item):
    """Own photo (static/images/<slug>.jpg) wins if present; otherwise the generated illustration."""
    urls = [f"/static/images/{slug(item)}.svg"]
    if os.path.exists(os.path.join(os.path.dirname(__file__), "static", "images", slug(item) + ".jpg")):
        urls.insert(0, f"/static/images/{slug(item)}.jpg")
    return urls

DESC = {
 1: {"en": "A thin, crispy rice-and-lentil crepe filled with spiced potato and onion masala, served with coconut chutney and sambar.", "te": "బియ్యం, మినప్పప్పు పిండితో చేసిన పలుచని కరకరలాడే దోసె, లోపల మసాలా బంగాళదుంప కూర, కొబ్బరి చట్నీ మరియు సాంబార్‌తో వడ్డిస్తారు.", "hi": "चावल और उड़द दाल के घोल से बना पतला कुरकुरा डोसा, जिसमें मसालेदार आलू भरा होता है, नारियल की चटनी और सांभर के साथ परोसा जाता है।", "spice": "medium"},
 2: {"en": "A thin, golden and crispy crepe made from fermented rice and lentil batter, served with chutney and sambar.", "te": "పులియబెట్టిన బియ్యం, మినప్పప్పు పిండితో చేసిన పలుచని బంగారు రంగు కరకరలాడే దోసె, చట్నీ మరియు సాంబార్‌తో.", "hi": "खमीर उठे चावल और दाल के घोल से बना पतला सुनहरा कुरकुरा डोसा, चटनी और सांभर के साथ।", "spice": "mild"},
 3: {"en": "Soft, fluffy steamed rice-and-lentil cakes, light on the stomach, served with chutney and sambar.", "te": "ఆవిరిపై ఉడికించిన మెత్తని బియ్యం, మినప్పప్పు ఇడ్లీలు, చట్నీ మరియు సాంబార్‌తో, తేలికగా జీర్ణమవుతాయి.", "hi": "भाप में पके नरम चावल-दाल के इडली, चटनी और सांभर के साथ, पेट के लिए हल्के।", "spice": "mild"},
 4: {"en": "Fragrant basmati rice cooked with mixed vegetables, saffron and whole spices, served with raita.", "te": "కూరగాయలు, కుంకుమపువ్వు మరియు సుగంధ ద్రవ్యాలతో వండిన సువాసనగల బాస్మతి బియ్యం, రైతాతో వడ్డిస్తారు.", "hi": "सब्जियों, केसर और खड़े मसालों के साथ पकाया गया खुशबूदार बासमती चावल, रायते के साथ।", "spice": "medium"},
 5: {"en": "Soft paneer cubes in a rich, creamy tomato-butter gravy with mild spices, best with naan or rice.", "te": "మృదువైన పనీర్ ముక్కలు, క్రీమీ టమాటా వెన్న గ్రేవీలో, నాన్ లేదా అన్నంతో బాగుంటుంది.", "hi": "मुलायम पनीर के टुकड़े, मलाईदार टमाटर-मक्खन की ग्रेवी में, नान या चावल के साथ बढ़िया।", "spice": "mild"},
 6: {"en": "Rice stir-fried with carrots, beans, cabbage and spring onions in soy and pepper, a mild Indo-Chinese favourite.", "te": "క్యారెట్, బీన్స్, క్యాబేజీ మరియు ఉల్లికాడలతో సోయా, మిరియాల రుచిలో వేయించిన అన్నం.", "hi": "गाजर, बीन्स, पत्तागोभी और हरी प्याज के साथ सोया और काली मिर्च में तला हुआ चावल।", "spice": "mild"},
 7: {"en": "Chilled blended coffee with milk and ice cream, creamy and sweet.", "te": "పాలు మరియు ఐస్‌క్రీమ్‌తో కలిపిన చల్లని క్రీమీ తీపి కాఫీ.", "hi": "दूध और आइसक्रीम के साथ ब्लेंड की हुई ठंडी, मलाईदार और मीठी कॉफी।", "spice": None},
 8: {"en": "Fresh, sweet and thick juice made from ripe Alphonso mangoes, served chilled.", "te": "పండిన అల్ఫోన్సో మామిడి పండ్లతో చేసిన తాజా, తీపి, చిక్కని చల్లని జ్యూస్.", "hi": "पके अल्फोंसो आम से बना ताज़ा, मीठा और गाढ़ा ठंडा जूस।", "spice": None},
}
SPICE = {"mild": {"en": "mild", "te": "తక్కువ కారం", "hi": "हल्का तीखा"}, "medium": {"en": "medium", "te": "మధ్యస్థ కారం", "hi": "मध्यम तीखा"}}
DESCRIBE_WORDS = ["what is", "what's", "what are", "tell me about", "describe", "explain", "ingredients", "what does", "about the",
    "అంటే ఏమిటి", "అంటే ఏంటి", "గురించి", "వివరించ", "ఏమిటి", "ఏంటి", "చెప్పండి", "చెప్పు",
    "क्या है", "क्या होता है", "के बारे में", "बताओ", "बताइए", "बताएं", "बताना", "समझाओ"]
NUMS = {"a": 1, "an": 1, "one": 1, "single": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
        "ఒక": 1, "ఒకటి": 1, "రెండు": 2, "మూడు": 3, "నాలుగు": 4, "ఐదు": 5, "ఆరు": 6, "ఏడు": 7, "ఎనిమిది": 8, "తొమ్మిది": 9, "పది": 10,
        "एक": 1, "दो": 2, "तीन": 3, "चार": 4, "पांच": 5, "पाँच": 5, "छह": 6, "छः": 6, "सात": 7, "आठ": 8, "नौ": 9, "दस": 10}
CUSTOM = {  # keyword -> custom key
 "less spicy": "less_spicy", "mild": "less_spicy", "తక్కువ కారం": "less_spicy", "कम तीखा": "less_spicy", "कम मसालेदार": "less_spicy",
 "extra spicy": "spicy", "spicy": "spicy", "ఎక్కువ కారం": "spicy", "ज्यादा तीखा": "spicy", "तीखा": "spicy",
 "no sugar": "no_sugar", "without sugar": "no_sugar", "sugar free": "no_sugar", "చక్కెర వద్దు": "no_sugar", "बिना चीनी": "no_sugar", "चीनी नहीं": "no_sugar",
 "no ice": "no_ice", "without ice": "no_ice", "ఐస్ వద్దు": "no_ice", "बिना बर्फ": "no_ice", "बिना आइस": "no_ice",
 "extra sugar": "extra_sugar", "more sugar": "extra_sugar", "extra sweet": "extra_sugar", "ఎక్కువ చక్కెర": "extra_sugar", "ज्यादा चीनी": "extra_sugar", "एक्स्ट्रा चीनी": "extra_sugar",
 "less sugar": "less_sugar", "less sweet": "less_sugar", "తక్కువ చక్కెర": "less_sugar", "कम चीनी": "less_sugar",
 "extra ice": "extra_ice", "more ice": "extra_ice", "ఎక్కువ ఐస్": "extra_ice", "ज्यादा बर्फ": "extra_ice", "ज्यादा आइस": "extra_ice",
 "కారంగా": "spicy", "మసాలా ఎక్కువ": "spicy", "मसालेदार": "spicy", "కారం తక్కువ": "less_spicy",
 "extra onions": "extra_onions", "extra onion": "extra_onions", "more onions": "extra_onions", "ఎక్కువ ఉల్లిపాయలు": "extra_onions", "ఎక్కువ ఉల్లిపాయ": "extra_onions", "ज्यादा प्याज": "extra_onions", "एक्स्ट्रा प्याज": "extra_onions",
 "no onions": "no_onions", "no onion": "no_onions", "without onions": "no_onions", "without onion": "no_onions", "ఉల్లిపాయ వద్దు": "no_onions", "बिना प्याज": "no_onions", "प्याज नहीं": "no_onions",
 "extra cheese": "extra_cheese", "more cheese": "extra_cheese", "ఎక్కువ చీజ్": "extra_cheese", "ज्यादा चीज": "extra_cheese",
 "extra butter": "extra_butter", "more butter": "extra_butter", "ఎక్కువ వెన్న": "extra_butter", "ज्यादा मक्खन": "extra_butter", "ज्यादा बटर": "extra_butter",
 "extra chutney": "extra_chutney", "more chutney": "extra_chutney", "ఎక్కువ చట్నీ": "extra_chutney", "ज्यादा चटनी": "extra_chutney",
 "extra sambar": "extra_sambar", "more sambar": "extra_sambar", "ఎక్కువ సాంబార్": "extra_sambar", "ज्यादा सांभर": "extra_sambar",
 "extra crispy": "extra_crispy", "crispy": "extra_crispy", "well done": "extra_crispy", "ఎక్కువ క్రిస్పీ": "extra_crispy", "कुरकुरा": "extra_crispy", "क्रिस्पी": "extra_crispy",
 "less oil": "less_oil", "low oil": "less_oil", "తక్కువ నూనె": "less_oil", "कम तेल": "less_oil",
 "no garlic": "no_garlic", "without garlic": "no_garlic", "వెల్లుల్లి వద్దు": "no_garlic", "बिना लहसुन": "no_garlic", "लहसुन नहीं": "no_garlic",
}
CUSTOM_LABEL = {
 "en": {"spicy": "extra spicy", "less_spicy": "less spicy", "no_sugar": "no sugar", "no_ice": "no ice", "extra_onions": "extra onions", "no_onions": "no onions", "extra_cheese": "extra cheese", "extra_butter": "extra butter", "extra_chutney": "extra chutney", "extra_sambar": "extra sambar", "extra_crispy": "extra crispy", "less_oil": "less oil", "no_garlic": "no garlic", "extra_sugar": "extra sugar", "less_sugar": "less sugar", "extra_ice": "extra ice"},
 "te": {"spicy": "ఎక్కువ కారం", "less_spicy": "తక్కువ కారం", "no_sugar": "చక్కెర లేకుండా", "no_ice": "ఐస్ లేకుండా", "extra_onions": "ఎక్కువ ఉల్లిపాయలు", "no_onions": "ఉల్లిపాయ లేకుండా", "extra_cheese": "ఎక్కువ చీజ్", "extra_butter": "ఎక్కువ వెన్న", "extra_chutney": "ఎక్కువ చట్నీ", "extra_sambar": "ఎక్కువ సాంబార్", "extra_crispy": "ఎక్కువ క్రిస్పీ", "less_oil": "తక్కువ నూనె", "no_garlic": "వెల్లుల్లి లేకుండా", "extra_sugar": "ఎక్కువ చక్కెర", "less_sugar": "తక్కువ చక్కెర", "extra_ice": "ఎక్కువ ఐస్"},
 "hi": {"spicy": "ज्यादा तीखा", "less_spicy": "कम तीखा", "no_sugar": "बिना चीनी", "no_ice": "बिना बर्फ", "extra_onions": "ज्यादा प्याज", "no_onions": "बिना प्याज", "extra_cheese": "ज्यादा चीज़", "extra_butter": "ज्यादा मक्खन", "extra_chutney": "ज्यादा चटनी", "extra_sambar": "ज्यादा सांभर", "extra_crispy": "ज्यादा कुरकुरा", "less_oil": "कम तेल", "no_garlic": "बिना लहसुन", "extra_sugar": "ज्यादा चीनी", "less_sugar": "कम चीनी", "extra_ice": "ज्यादा बर्फ"},
}
NUMWORDS = {"en": ["", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"],
            "te": ["", "ఒక", "రెండు", "మూడు", "నాలుగు", "ఐదు", "ఆరు", "ఏడు", "ఎనిమిది", "తొమ్మిది", "పది"],
            "hi": ["", "एक", "दो", "तीन", "चार", "पांच", "छह", "सात", "आठ", "नौ", "दस"]}
TEMPLATES = {
 "en": {"ok": "I understood your order. {items}. Would you like to confirm?", "and": "and",
        "unsure": "Sorry, I could not find any menu items in that. Please repeat or type your order.",
        "price": "Price {p} rupees.", "spice": "Spice level: {s}.", "placed": "Your order has been placed. Thank you!", "cancel": "Your order has been cancelled.", "empty": "Your cart is empty."},
 "te": {"ok": "మీ ఆర్డర్ నాకు అర్థమైంది. {items}. ఆర్డర్ నిర్ధారించాలా?", "and": "మరియు",
        "unsure": "క్షమించండి, మెనూలో ఏ ఐటెమ్ కనబడలేదు. దయచేసి మళ్లీ చెప్పండి లేదా టైప్ చేయండి.",
        "price": "ధర {p} రూపాయలు.", "spice": "కారం స్థాయి: {s}.", "placed": "మీ ఆర్డర్ నమోదైంది. ధన్యవాదాలు!", "cancel": "మీ ఆర్డర్ రద్దు చేయబడింది.", "empty": "మీ కార్ట్ ఖాళీగా ఉంది."},
 "hi": {"ok": "मैंने आपका ऑर्डर समझ लिया है। {items}। क्या आप ऑर्डर की पुष्टि करना चाहते हैं?", "and": "और",
        "unsure": "माफ़ कीजिए, मुझे मेन्यू का कोई आइटम समझ नहीं आया। कृपया दोबारा बोलें या टाइप करें।",
        "price": "कीमत {p} रुपये।", "spice": "तीखापन: {s}।", "placed": "आपका ऑर्डर दे दिया गया है। धन्यवाद!", "cancel": "आपका ऑर्डर रद्द कर दिया गया है।", "empty": "आपका कार्ट खाली है।"},
}
LANGUAGES = [("en-IN", "English", "English", 1), ("te-IN", "Telugu", "తెలుగు", 1), ("hi-IN", "Hindi", "हिन्दी", 1)] + [
    (c, n, nat, 2) for c, n, nat in [
        ("ta-IN", "Tamil", "தமிழ்"), ("kn-IN", "Kannada", "ಕನ್ನಡ"), ("ml-IN", "Malayalam", "മലയാളം"), ("mr-IN", "Marathi", "मराठी"),
        ("bn-IN", "Bengali", "বাংলা"), ("gu-IN", "Gujarati", "ગુજરાતી"), ("pa-IN", "Punjabi", "ਪੰਜਾਬੀ"), ("ur-IN", "Urdu", "اردو"),
        ("or-IN", "Odia", "ଓଡ଼ିଆ"), ("as-IN", "Assamese", "অসমীয়া"), ("ks-IN", "Kashmiri", "کٲشُر"), ("kok-IN", "Konkani", "कोंकणी"),
        ("mni-IN", "Manipuri", "ꯃꯦꯇꯤꯂꯣꯟ"), ("ne-IN", "Nepali", "नेपाली"), ("sa-IN", "Sanskrit", "संस्कृतम्"), ("sd-IN", "Sindhi", "سنڌي"),
        ("doi-IN", "Dogri", "डोगरी"), ("sat-IN", "Santali", "ᱥᱟᱱᱛᱟᱲᱤ"), ("mai-IN", "Maithili", "मैथिली"), ("brx-IN", "Bodo", "बड़ो")]]


def localized_name(item, lang):
    return item["names"].get(lang, item["name"])


def norm(text):
    text = re.sub("[\u200b-\u200d\ufeff]", "", text)
    text = re.sub(r"[.,!?;:।|\"'()\-]", " ", text.lower())
    return re.sub(r"\s+", " ", text).strip()


def parse_full(text):
    """Rule-based matcher: longest alias first, quantity from words just before the item, customizations nearby."""
    t = " " + norm(text) + " "
    aliases = sorted(((a, it) for it in MENU for a in it["alias"]), key=lambda p: -len(p[0]))
    used, hits = [], []
    for a, it in aliases:
        for m in re.finditer(re.escape(a), t):
            s, e = m.span()
            if any(s < ue and e > us for us, ue in used):
                continue
            used.append((s, e)); hits.append((s, e, it))
    hits.sort(key=lambda h: h[0])
    items, prev_end, leftover = [], 0, []
    for s, e, it in hits:
        toks = t[prev_end:s].split()[-3:]
        qty = 1
        for tok in reversed(toks):
            if tok.isdigit(): qty = int(tok); break
            if tok in NUMS: qty = NUMS[tok]; break
        items.append({"id": it["id"], "qty": max(1, min(qty, 20)), "notes": [], "span": (s, e)})
        prev_end = e
    # customizations: attach to the closest matched item that supports it
    for kw, key in sorted(CUSTOM.items(), key=lambda p: -len(p[0])):
        for m in re.finditer(re.escape(kw), t):
            if any(m.start() < ue and m.end() > us for us, ue in used):
                continue
            used.append(m.span())
            cands = [i for i in items if key in next(x for x in MENU if x["id"] == i["id"])["opts"]]
            if cands:
                best = min(cands, key=lambda i: min(abs(m.start() - i["span"][1]), abs(m.end() - i["span"][0])))
                if key not in best["notes"]: best["notes"].append(key)
            elif items and CUSTOM_LABEL["en"][key] not in leftover:
                leftover.append(CUSTOM_LABEL["en"][key])  # item doesn't offer it -> goes to special instructions
    # free-text English extras, e.g. "extra paneer", "no mushrooms"
    for m in re.finditer(r"\b(extra|more|no|without|less)\s+([a-z]+)\b", t):
        if items and m.group(2) not in ("and", "the", "with", "a", "an", "of", "please", "than", "more", "thanks", "thank", "need", "problem", "one", "other") and not any(m.start() < ue and m.end() > us for us, ue in used):
            used.append(m.span()); tag = "x:" + m.group(0)
            best = min(items, key=lambda i: min(abs(m.start() - i["span"][1]), abs(m.end() - i["span"][0])))
            if tag not in best["notes"]: best["notes"].append(tag)
    merged = {}
    for i in items:
        k = (i["id"], tuple(sorted(i["notes"])))
        if k in merged: merged[k]["qty"] += i["qty"]
        else: merged[k] = {"id": i["id"], "qty": i["qty"], "notes": sorted(i["notes"])}
    return list(merged.values()), leftover


def note_label(n, L="en"):
    if n.startswith("x:"): return re.sub(r"[^\w\s,.\-]", "", n[2:])[:40]
    return CUSTOM_LABEL[L].get(n, "")


def describe(iid, lang):
    L = lang if lang in TEMPLATES else "en"; it = next(x for x in MENU if x["id"] == iid); d = DESC[iid]; tpl = TEMPLATES[L]
    parts = [localized_name(it, L) + ".", d[L]]
    if d["spice"]: parts.append(tpl["spice"].format(s=SPICE[d["spice"]][L]))
    parts.append(tpl["price"].format(p=it["price"]))
    return " ".join(parts)


def phrase(items, lang):
    tpl = TEMPLATES.get(lang, TEMPLATES["en"]); L = lang if lang in TEMPLATES else "en"
    parts = []
    for i in items:
        it = next(x for x in MENU if x["id"] == i["id"])
        q = NUMWORDS[L][i["qty"]] if i["qty"] <= 10 else str(i["qty"])
        notes = ", ".join(note_label(n, L) for n in i["notes"])
        parts.append(f"{q} {localized_name(it, L if L != 'en' else 'en')}" + (f" ({notes})" if notes else ""))
    return f" {tpl['and']} ".join(parts) if len(parts) < 3 else ", ".join(parts[:-1]) + f" {tpl['and']} " + parts[-1]


# ---------- Conversational dialogue manager (rule-based, runs locally; no AI model / no API) ----------
CAT_L = {"Breakfast": {"en": "Breakfast", "te": "అల్పాహారం", "hi": "नाश्ता"}, "Mains": {"en": "Mains", "te": "ప్రధాన వంటకాలు", "hi": "मुख्य व्यंजन"}, "Beverages": {"en": "Beverages", "te": "పానీయాలు", "hi": "पेय"}}
CHAT_T = {
 "en": {"greet": "Hi, I'm the VocalDine assistant. What would you like to eat today? You can order, ask about a dish, or say 'menu'.",
        "added2": "Got it: {items}. Any special requests for the {name}, like {opts}? Or anything else?",
        "added": "Got it: {items}. Anything else, or shall I place the order?", "summary": "Here's your order: {items}. Total {total} rupees. Shall I place it?",
        "placing": "Placing your order now.", "removed": "Okay, I removed {items}.", "gone": "That item isn't in your cart.",
        "updated": "Done. {name} is now {qty}.", "custom": "Noted: {name}, {notes}.", "noted": "Noted. I'll pass that to the kitchen.",
        "empty": "Your cart is empty. What would you like to order?", "cart": "In your cart: {items}. Total {total} rupees.",
        "menu": "Here's our menu. {list}. What would you like?", "reco": "Many guests love {a} with {b}. Shall I add them?",
        "askmore": "Sure, what would you like to add?", "nochange": "No problem. Tell me what to change, or say 'menu' for options.",
        "cleared": "Okay, I cleared your cart.", "pricesay": "{name} is {p} rupees.", "thanks": "You're welcome! Enjoy your meal.",
        "unsure": "Sorry, I didn't catch that. You can order food, ask about a dish, or say 'menu'.",
        "chips": {"idle": ["Show menu", "Recommend something", "My cart"], "more": ["That's all", "Add more"], "yn": ["Yes", "No"]}},
 "te": {"greet": "నమస్కారం! నేను VocalDine అసిస్టెంట్‌ని. ఈ రోజు ఏమి తింటారు? ఆర్డర్ చేయండి, వంటకం గురించి అడగండి, లేదా 'మెనూ' అనండి.",
        "added2": "సరే: {items}. {name} కోసం ఏమైనా ప్రత్యేక అభ్యర్థనలు ఉన్నాయా, ఉదా. {opts}? లేక ఇంకేమైనా కావాలా?",
        "added": "సరే: {items}. ఇంకా ఏమైనా కావాలా, లేక ఆర్డర్ ఇవ్వమంటారా?", "summary": "మీ ఆర్డర్: {items}. మొత్తం {total} రూపాయలు. ఆర్డర్ ఇవ్వమంటారా?",
        "placing": "ఆర్డర్ ఇస్తున్నాను.", "removed": "సరే, {items} తీసివేశాను.", "gone": "ఆ ఐటెమ్ మీ కార్ట్‌లో లేదు.",
        "updated": "సరే. {name} ఇప్పుడు {qty}.", "custom": "నోట్ చేశాను: {name}, {notes}.", "noted": "నోట్ చేశాను. కిచెన్‌కి చెబుతాను.",
        "empty": "మీ కార్ట్ ఖాళీగా ఉంది. ఏమి ఆర్డర్ చేస్తారు?", "cart": "మీ కార్ట్‌లో: {items}. మొత్తం {total} రూపాయలు.",
        "menu": "ఇదిగో మా మెనూ. {list}. ఏమి కావాలి?", "reco": "చాలా మంది {a} తో {b} ఇష్టపడతారు. జోడించమంటారా?",
        "askmore": "సరే, ఏమి జోడించాలి?", "nochange": "పర్వాలేదు. ఏమి మార్చాలో చెప్పండి, లేదా 'మెనూ' అనండి.",
        "cleared": "సరే, మీ కార్ట్ ఖాళీ చేశాను.", "pricesay": "{name} ధర {p} రూపాయలు.", "thanks": "ధన్యవాదాలు! భోజనం ఆనందించండి.",
        "unsure": "క్షమించండి, అర్థం కాలేదు. ఆర్డర్ చేయండి, వంటకం గురించి అడగండి, లేదా 'మెనూ' అనండి.",
        "chips": {"idle": ["మెనూ", "సూచించు", "కార్ట్"], "more": ["అంతే", "ఇంకా కావాలి"], "yn": ["అవును", "వద్దు"]}},
 "hi": {"greet": "नमस्ते! मैं VocalDine असिस्टेंट हूँ। आज क्या खाना पसंद करेंगे? ऑर्डर करें, किसी डिश के बारे में पूछें, या 'मेन्यू' कहें।",
        "added2": "ठीक है: {items}। {name} के लिए कोई खास अनुरोध, जैसे {opts}? या और कुछ चाहिए?",
        "added": "ठीक है: {items}। और कुछ चाहिए, या ऑर्डर दे दूँ?", "summary": "आपका ऑर्डर: {items}। कुल {total} रुपये। क्या मैं ऑर्डर दे दूँ?",
        "placing": "ऑर्डर दे रहा हूँ।", "removed": "ठीक है, {items} हटा दिया।", "gone": "वह आइटम आपके कार्ट में नहीं है।",
        "updated": "हो गया। {name} अब {qty} है।", "custom": "नोट कर लिया: {name}, {notes}।", "noted": "नोट कर लिया। किचन को बता दूँगा।",
        "empty": "आपका कार्ट खाली है। क्या ऑर्डर करना चाहेंगे?", "cart": "आपके कार्ट में: {items}। कुल {total} रुपये।",
        "menu": "यह हमारा मेन्यू है। {list}। आप क्या लेंगे?", "reco": "बहुत से लोग {a} के साथ {b} पसंद करते हैं। क्या जोड़ दूँ?",
        "askmore": "ज़रूर, क्या जोड़ना है?", "nochange": "कोई बात नहीं। बताइए क्या बदलना है, या 'मेन्यू' कहें।",
        "cleared": "ठीक है, कार्ट खाली कर दिया।", "pricesay": "{name} की कीमत {p} रुपये है।", "thanks": "आपका स्वागत है! खाने का आनंद लें।",
        "unsure": "माफ़ कीजिए, समझ नहीं आया। ऑर्डर करें, डिश के बारे में पूछें, या 'मेन्यू' कहें।",
        "chips": {"idle": ["मेन्यू", "सुझाव", "कार्ट"], "more": ["बस इतना", "और चाहिए"], "yn": ["हाँ", "नहीं"]}},
}
K = lambda *w: [norm(x) for x in w]
YES_K = K("yes", "yeah", "yep", "yup", "confirm", "ok", "okay", "sure", "place order", "go ahead", "అవును", "సరే", "నిర్ధారించు", "కన్ఫర్మ్", "ఓకే", "हाँ", "हां", "जी हाँ", "ठीक है", "कन्फर्म", "पुष्टि")
NO_K = K("no", "nope", "nah", "no thanks", "వద్దు", "లేదు", "नहीं", "नही", "मत")
DONE_K = K("that s all", "that is all", "nothing else", "no more", "that s it", "thats it", "done", "finish", "అంతే", "చాలు", "ఇంకేమీ వద్దు", "बस इतना", "और कुछ नहीं", "हो गया", "बस")
MORE_K = K("add more", "more items", "something else", "ఇంకా కావాలి", "और चाहिए", "कुछ और")
CONFIRM_K = K("place order", "place my order", "place the order", "confirm order", "confirm my order", "checkout", "check out", "order now", "ఆర్డర్ ఇవ్వు", "నిర్ధారించు", "కన్ఫర్మ్", "ऑर्डर दे", "ऑर्डर कन्फर्म")
REMOVE_K = K("remove", "delete", "take out", "drop", "తీసివేయి", "తీసేయి", "తీసివేయండి", "हटाओ", "हटा दो", "निकालो")
CLEAR_K = K("cancel order", "cancel my order", "cancel the order", "clear cart", "clear my cart", "empty cart", "empty the cart", "start over", "clear everything", "cancel", "రద్దు", "रद्द", "कैंसल", "कार्ट खाली", "కార్ట్ ఖాళీ")
PRICE_K = K("how much", "price", "cost", "ధర", "कीमत", "कितना", "कितने", "दाम")
CART_K = K("my cart", "cart", "my order", "what did i order", "what have i ordered", "total", "bill", "కార్ట్", "कार्ट", "मेरा ऑर्डर", "कुल")
MENU_K = K("menu", "what do you have", "what s available", "what do you serve", "options", "breakfast", "drinks", "beverages", "mains", "main course", "మెనూ", "మెను", "మెన్యూ", "మెన్యు", "ఏమున్నాయి", "ఏం ఉన్నాయి", "ఏమేమి ఉన్నాయి", "ఏమి ఉన్నాయి", "ఏం ఉంది", "అల్పాహారం", "టిఫిన్", "పానీయాలు", "డ్రింక్స్", "ప్రధాన వంటకాలు", "मेन्यू", "मेनू", "मैन्यू", "क्या क्या है", "आपके पास क्या", "नाश्ता", "पेय", "ड्रिंक्स", "मुख्य व्यंजन")
RECO_K = K("recommend", "suggest", "popular", "best", "special", "what should i", "సూచించ", "సలహా", "सुझाव", "सुझाओ")
GREET_K = K("hi", "hello", "hey", "good morning", "good evening", "good afternoon", "namaste", "నమస్కారం", "నమస్తే", "హలో", "नमस्ते", "हैलो", "हेलो")
THANKS_K = K("thank", "thanks", "thank you", "ధన్యవాదాలు", "థాంక్స్", "धन्यवाद", "शुक्रिया", "थैंक्स")
DESC_K = [norm(w) for w in DESCRIBE_WORDS]


def has(low, words):
    pad = f" {low} "
    return any((f" {w} " in pad) if re.fullmatch(r"[a-z ]+", w) else (w in low) for w in words)

def num_in(low):
    for tok in low.split():
        if tok.isdigit(): return int(tok)
        if tok in NUMS and tok not in ("a", "an"): return NUMS[tok]

def total_of(cart): return sum(next(m for m in MENU if m["id"] == c["id"])["price"] * c["qty"] for c in cart)

def merge_cart(cart):
    out = {}
    for c in cart:
        k = (c["id"], tuple(sorted(c["notes"])))
        if k in out: out[k]["qty"] += c["qty"]
        else: out[k] = {"id": c["id"], "qty": c["qty"], "notes": sorted(c["notes"])}
    cart[:] = list(out.values())

def clean_cart(raw):
    out = []
    for c in (raw if isinstance(raw, list) else [])[:30]:
        try: i, q = int(c["id"]), int(c["qty"])
        except (KeyError, ValueError, TypeError): continue
        if any(m["id"] == i for m in MENU) and 1 <= q <= 50:
            out.append({"id": i, "qty": q, "notes": [str(n)[:50] for n in (c.get("notes") or [])[:8]]})
    return out

def menu_list(L, cat=None):
    return ". ".join(f"{CAT_L[c][L]}: " + ", ".join(f"{localized_name(m, L)} {m['price']}" for m in MENU if m["cat"] == c) for c in CAT_L if not cat or c == cat)


def converse(text, L, cart, st):
    """One dialogue turn. Mutates cart and st (stage/last/pending/instr). Returns (reply, action, chip-set)."""
    T = CHAT_T[L]; low = norm(text); nwords = len(low.split())
    nm = lambda i: localized_name(next(m for m in MENU if m["id"] == i), L)
    items, leftover = parse_full(text)
    ids = list(dict.fromkeys(i["id"] for i in items))
    out = lambda reply, action=None: (reply, action, {"await_more": "more", "await_confirm": "yn", "await_suggest": "yn"}.get(st["stage"], "idle"))
    if text == "__greet__":
        st["stage"] = "idle"; return out(T["greet"])
    if items and has(low, DESC_K): return out(" ".join(describe(i, L) for i in ids[:2]))
    if items and has(low, PRICE_K): return out(" ".join(T["pricesay"].format(name=nm(i), p=next(m for m in MENU if m["id"] == i)["price"]) for i in ids[:3]))
    if cart and (has(low, REMOVE_K) or (items and has(low, ["cancel"]))) and (ids or st["last"]):
        targets = ids or [st["last"]]
        if not any(c["id"] in targets for c in cart): return out(T["gone"])
        cart[:] = [c for c in cart if c["id"] not in targets]; st["stage"] = "idle"; st["last"] = cart[-1]["id"] if cart else None
        return out(T["removed"].format(items=", ".join(nm(i) for i in targets)) + ("" if cart else " " + T["empty"]))
    if has(low, CLEAR_K):
        cart[:] = []; st.update(stage="idle", last=None, pending=[], instr=""); return out(T["cleared"], "clear")
    custom_like = has(low, list(CUSTOM)) or bool(re.search(r"\b(extra|without|less)\s+[a-z]+", low)) or bool(
        re.search(r"\bno\s+(?!more\b|thanks\b|thank\b|problem\b|need\b|that\b|it\b|i\b|nothing\b|not\b|please\b|sir\b)[a-z]+", low))
    if st["stage"] != "idle" and not items and nwords <= 6 and not custom_like:  # answering the assistant's last question
        if has(low, MORE_K): st["stage"] = "idle"; return out(T["askmore"])
        n_, y_, d_ = has(low, NO_K), has(low, YES_K), has(low, DONE_K)
        if st["stage"] == "await_confirm":
            if n_: st["stage"] = "idle"; return out(T["nochange"])
            if y_:
                st["stage"] = "idle"; return out(T["placing"], "place_order") if cart else out(T["empty"])
        elif st["stage"] == "await_suggest":
            if n_: st["stage"] = "idle"; return out(T["nochange"])
            if y_:
                if not st["pending"]: st["stage"] = "idle"; return out(T["askmore"])
                cart.extend(st["pending"]); merge_cart(cart); st["last"] = st["pending"][-1]["id"]
                txt = phrase(st["pending"], L); st["pending"] = []; st["stage"] = "await_more"; return out(T["added"].format(items=txt))
        elif st["stage"] == "await_more":
            if n_ or d_:
                if not cart: st["stage"] = "idle"; return out(T["empty"])
                st["stage"] = "await_confirm"; return out(T["summary"].format(items=phrase(cart, L), total=total_of(cart)))
            if y_: st["stage"] = "idle"; return out(T["askmore"])
    if st["stage"] == "idle" and cart and not items and nwords <= 3 and has(low, YES_K) and not has(low, NO_K):  # bare "yes" with items in cart
        st["stage"] = "await_confirm"; return out(T["summary"].format(items=phrase(cart, L), total=total_of(cart)))
    if items:  # ordering
        cart.extend({"id": i["id"], "qty": i["qty"], "notes": list(i["notes"])} for i in items); merge_cart(cart)
        st["stage"] = "await_more"
        if leftover: st["instr"] = ", ".join(filter(None, [st["instr"], *leftover]))[:300]
        ask = next((i for i in items if next(m for m in MENU if m["id"] == i["id"])["opts"]), None) if not any(i["notes"] for i in items) else None
        st["last"] = (ask or items[-1])["id"]
        if ask:  # invite spoken customization, e.g. "extra spicy"
            opts = ", ".join(CUSTOM_LABEL[L][k] for k in next(m for m in MENU if m["id"] == ask["id"])["opts"][:3])
            return out(T["added2"].format(items=phrase(items, L), name=nm(ask["id"]), opts=opts))
        return out(T["added"].format(items=phrase(items, L)))
    m = re.match(r"^(?:special instructions?|instructions?|note|remark)[: ,]+(.+)$", text.strip(), re.I)
    if m:
        st["instr"] = ", ".join(filter(None, [st["instr"], m.group(1).strip()[:150]]))[:300]; return out(T["noted"])
    line = next((c for c in cart if c["id"] == st["last"]), None)
    if line:  # follow-ups about the dish we just talked about: "make it three", "one more", "make it extra spicy"
        n = num_in(low)
        if n and 1 <= n <= 20 and re.search(r"\b(make it|make that|change it to|change to|set to|only|just)\b", low):
            line["qty"] = n; return out(T["updated"].format(name=nm(line["id"]), qty=n))
        if re.search(r"\b(one more|another|one extra)\b", low):
            line["qty"] = min(line["qty"] + 1, 20); return out(T["updated"].format(name=nm(line["id"]), qty=line["qty"]))
        its, left = parse_full(next(x for x in MENU if x["id"] == line["id"])["name"] + " " + text)
        notes = next((i["notes"] for i in its if i["id"] == line["id"]), [])
        if left: st["instr"] = ", ".join(filter(None, [st["instr"], *left]))[:300]
        if left and not notes: st["stage"] = "await_more"; return out(T["noted"])
        if notes:
            for n in notes:
                line["notes"] = [x for x in line["notes"] if {x, n} != {"spicy", "less_spicy"}]
                if n not in line["notes"]: line["notes"].append(n)
            merge_cart(cart); st["stage"] = "await_more"
            return out(T["custom"].format(name=nm(line["id"]), notes=", ".join(note_label(n, L) for n in notes)))
    if has(low, CONFIRM_K) or has(low, DONE_K):
        if not cart: return out(T["empty"])
        st["stage"] = "await_confirm"; return out(T["summary"].format(items=phrase(cart, L), total=total_of(cart)))
    if has(low, CART_K): return out(T["cart"].format(items=phrase(cart, L), total=total_of(cart)) if cart else T["empty"])
    if has(low, MENU_K):
        cat = "Breakfast" if has(low, ["breakfast", "tiffin", "అల్పాహారం", "టిఫిన్", "नाश्ता"]) else "Beverages" if has(low, ["drinks", "beverages", "పానీయాలు", "డ్రింక్స్", "पेय", "ड्रिंक्स"]) else "Mains" if has(low, ["mains", "main course", "ప్రధాన", "मुख्य"]) else None
        return out(T["menu"].format(list=menu_list(L, cat)))
    if has(low, RECO_K):
        have = {c["id"] for c in cart}
        a, b = next(((x, y) for x, y in [(1, 7), (4, 8), (5, 6), (3, 7)] if not (x in have and y in have)), (1, 7))
        st["pending"] = [{"id": a, "qty": 1, "notes": []}, {"id": b, "qty": 1, "notes": []}]; st["stage"] = "await_suggest"
        return out(T["reco"].format(a=nm(a), b=nm(b)))
    if has(low, THANKS_K): return out(T["thanks"])
    if has(low, GREET_K) and nwords <= 4: return out(T["greet"])
    return out(T["unsure"])


@app.post("/api/chat")
def api_chat():
    d = request.get_json(silent=True) or {}
    text = str(d.get("text", "")).strip()[:300]; lang = str(d.get("lang", "en-IN")).split("-")[0]; L = lang if lang in TEMPLATES else "en"
    if not text: return jsonify(error="No text received"), 400
    raw = d.get("state") if isinstance(d.get("state"), dict) else {}
    cart = clean_cart(d.get("cart"))
    st = {"stage": raw.get("stage") if raw.get("stage") in ("idle", "await_more", "await_confirm", "await_suggest") else "idle",
          "last": raw.get("last") if isinstance(raw.get("last"), int) else None, "pending": clean_cart(raw.get("pending")), "instr": str(raw.get("instr", ""))[:300]}
    reply, action, chips = converse(text, L, cart, st)
    return jsonify(reply=reply, action=action, cart=cart, state=st, chips=CHAT_T[L]["chips"][chips], fallback=lang not in TEMPLATES)


# ---------- Database ----------
def db():
    conn = sqlite3.connect(DB_PATH); conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON"); return conn


def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY AUTOINCREMENT, total INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'Pending', language TEXT, instructions TEXT DEFAULT '', created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')));
        CREATE TABLE IF NOT EXISTS order_items(id INTEGER PRIMARY KEY AUTOINCREMENT, order_id INTEGER NOT NULL REFERENCES orders(id),
            item_id INTEGER NOT NULL, name TEXT NOT NULL, quantity INTEGER NOT NULL, unit_price INTEGER NOT NULL, notes TEXT DEFAULT '');""")
        if "instructions" not in [r[1] for r in c.execute("PRAGMA table_info(orders)")]:  # migrate older DBs
            c.execute("ALTER TABLE orders ADD COLUMN instructions TEXT DEFAULT ''")


def order_json(c, row):
    its = c.execute("SELECT name, quantity, unit_price, notes FROM order_items WHERE order_id=?", (row["id"],)).fetchall()
    return {**dict(row), "items": [dict(i) for i in its]}


# ---------- Routes ----------
@app.route("/")
def home(): return render_template("index.html")

@app.route("/kitchen")
def kitchen(): return render_template("kitchen.html")

@app.get("/api/menu")
def api_menu():
    return jsonify([{**{k: v for k, v in m.items() if k != "alias"}, "slug": slug(m), "imgs": image_urls(m)} for m in MENU])

@app.get("/api/languages")
def api_languages():
    return jsonify([{"code": c, "name": n, "native": nat, "tier": t, "parser": c[:2] in TEMPLATES} for c, n, nat, t in LANGUAGES])

@app.post("/api/parse")
def api_parse():
    data = request.get_json(silent=True) or {}
    text, code = str(data.get("text", "")).strip(), str(data.get("lang", "en-IN"))
    lang = code.split("-")[0]
    if not text: return jsonify(error="No text received"), 400
    items, leftover = parse_full(text); tpl = TEMPLATES.get(lang, TEMPLATES["en"])
    fallback = lang not in TEMPLATES
    low = norm(text)
    if items and any(w in low for w in DESCRIBE_WORDS):  # customer is asking about a dish, not ordering
        ids = list(dict.fromkeys(i["id"] for i in items))[:2]
        return jsonify(ok=True, mode="describe", ids=ids, items=[], fallback=fallback, message=" ".join(describe(i, lang) for i in ids))
    if not items:
        return jsonify(ok=False, items=[], message=tpl["unsure"], fallback=fallback)
    return jsonify(ok=True, mode="order", items=items, instructions=", ".join(leftover), message=tpl["ok"].format(items=phrase(items, lang)), fallback=fallback)

@app.get("/api/describe/<int:iid>")
def api_describe(iid):
    if not any(m["id"] == iid for m in MENU): return jsonify(error="Unknown item"), 404
    return jsonify(message=describe(iid, request.args.get("lang", "en-IN").split("-")[0]))

@app.get("/api/labels/all")
def api_labels_all(): return jsonify(CUSTOM_LABEL)

@app.get("/api/labels")
def api_labels(): return jsonify(CUSTOM_LABEL["en"])

@app.get("/api/messages/<lang>")
def api_messages(lang):
    tpl = TEMPLATES.get(lang.split("-")[0], TEMPLATES["en"])
    return jsonify({**{k: tpl[k] for k in ("placed", "cancel", "empty")}, "cleared": CHAT_T.get(lang.split("-")[0], CHAT_T["en"])["cleared"]})

@app.post("/api/orders")
def create_order():
    data = request.get_json(silent=True) or {}
    lines = data.get("items") or []
    if not lines: return jsonify(error="Cart is empty"), 400
    menu = {m["id"]: m for m in MENU}; total, rows = 0, []
    for l in lines:
        try: iid, qty = int(l["id"]), int(l["qty"])
        except (KeyError, ValueError, TypeError): return jsonify(error="Invalid item"), 400
        if iid not in menu or not 1 <= qty <= 50: return jsonify(error="Invalid item or quantity"), 400
        notes = ", ".join(x for x in (note_label(str(n)) for n in (l.get("notes") or [])[:8]) if x)
        total += menu[iid]["price"] * qty; rows.append((iid, menu[iid]["name"], qty, menu[iid]["price"], notes))
    with db() as c:
        oid = c.execute("INSERT INTO orders(total, language, instructions) VALUES(?,?,?)", (total, str(data.get("lang", "")), str(data.get("instructions", "")).strip()[:300])).lastrowid
        c.executemany("INSERT INTO order_items(order_id,item_id,name,quantity,unit_price,notes) VALUES(?,?,?,?,?,?)", [(oid, *r) for r in rows])
        return jsonify(order_json(c, c.execute("SELECT * FROM orders WHERE id=?", (oid,)).fetchone())), 201

@app.get("/api/orders")
def list_orders():
    with db() as c:
        return jsonify([order_json(c, r) for r in c.execute("SELECT * FROM orders ORDER BY id DESC LIMIT 100")])

@app.patch("/api/orders/<int:oid>/status")
def set_status(oid):
    status = (request.get_json(silent=True) or {}).get("status")
    if status not in STATUSES: return jsonify(error="Invalid status"), 400
    with db() as c:
        if not c.execute("UPDATE orders SET status=? WHERE id=?", (status, oid)).rowcount: return jsonify(error="Not found"), 404
        return jsonify(order_json(c, c.execute("SELECT * FROM orders WHERE id=?", (oid,)).fetchone()))

init_db()
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
