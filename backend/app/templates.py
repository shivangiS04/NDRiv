"""Customer-facing copy in English / Hinglish (Roman) / Hindi (Devanagari) / Tamil.

Policy baked into the copy: no promises of refunds/discounts/free delivery, no fabricated links,
no claim of success before TMS verification (success texts are only used after verification).
"""
from datetime import date

LANGS = ("en", "hinglish", "hi", "ta")

SLOT_LABEL = {
    "en": {"morning": "morning", "afternoon": "afternoon", "evening": "evening"},
    "hinglish": {"morning": "subah", "afternoon": "dopahar", "evening": "shaam"},
    "hi": {"morning": "सुबह", "afternoon": "दोपहर", "evening": "शाम"},
    "ta": {"morning": "காலை", "afternoon": "மதியம்", "evening": "மாலை"},
}
MONTHS = {
    "en": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
    "hi": ["जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून", "जुलाई", "अगस्त", "सितंबर", "अक्टूबर", "नवंबर", "दिसंबर"],
    "ta": ["ஜனவரி", "பிப்ரவரி", "மார்ச்", "ஏப்ரல்", "மே", "ஜூன்", "ஜூலை", "ஆகஸ்ட்", "செப்டம்பர்", "அக்டோபர்", "நவம்பர்", "டிசம்பர்"],
}
WEEKDAYS = {
    "en": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
    "hi": ["सोमवार", "मंगलवार", "बुधवार", "गुरुवार", "शुक्रवार", "शनिवार", "रविवार"],
    "ta": ["திங்கள்", "செவ்வாய்", "புதன்", "வியாழன்", "வெள்ளி", "சனி", "ஞாயிறு"],
}


def fmt_date(d: date, lang: str) -> str:
    k = "en" if lang in ("en", "hinglish") else lang
    return f"{d.day} {MONTHS[k][d.month - 1]} ({WEEKDAYS[k][d.weekday()]})"


def fmt_day(d: date, lang: str) -> str:
    """Compact form for lists inside parentheses ("Mon 21 Dec"), so the copy never nests brackets."""
    k = "en" if lang in ("en", "hinglish") else lang
    return f"{WEEKDAYS[k][d.weekday()]} {d.day} {MONTHS[k][d.month - 1]}"


def slot_label(slot: str, lang: str) -> str:
    return SLOT_LABEL[lang][slot]


T: dict[str, dict[str, str]] = {
    # ------------------------------------------------------------------ openings
    "open_not_reached": {
        "en": "Hi {name}! This is Dellivery about your {brand} order (AWB {awb}). Our courier tried to deliver but couldn't reach you. Would you like us to try again? Please tell me a day ({window}) and a time: morning, afternoon or evening.",
        "hinglish": "Hi {name}! Dellivery se bol rahe hain, aapke {brand} order (AWB {awb}) ke baare mein. Courier aapko reach nahi kar paya. Kya hum dobara delivery try karein? Please din batayein ({window}) aur time: subah, dopahar ya shaam.",
        "hi": "नमस्ते {name}! यह Dellivery है, आपके {brand} ऑर्डर (AWB {awb}) के बारे में। कूरियर आप तक पहुँच नहीं पाया। क्या हम दोबारा डिलीवरी की कोशिश करें? कृपया दिन बताइए ({window}) और समय: सुबह, दोपहर या शाम।",
        "ta": "வணக்கம் {name}! இது Dellivery, உங்கள் {brand} ஆர்டர் (AWB {awb}) பற்றி. கூரியரால் உங்களைத் தொடர்பு கொள்ள முடியவில்லை. மீண்டும் டெலிவரி செய்யலாமா? தயவுசெய்து நாள் ({window}) மற்றும் நேரம் (காலை, மதியம் அல்லது மாலை) சொல்லுங்கள்.",
    },
    "open_later": {
        "en": "Hi {name}! This is Dellivery about your {brand} order (AWB {awb}). You asked the courier to come later. Which day ({window}) and time (morning, afternoon or evening) works best for you?",
        "hinglish": "Hi {name}! Dellivery se, aapke {brand} order (AWB {awb}) ke baare mein. Aapne courier ko baad mein aane ko kaha tha. Kaun sa din ({window}) aur time (subah, dopahar ya shaam) theek rahega?",
        "hi": "नमस्ते {name}! Dellivery की ओर से, आपके {brand} ऑर्डर (AWB {awb}) के बारे में। आपने कूरियर को बाद में आने को कहा था। कौन सा दिन ({window}) और समय (सुबह, दोपहर या शाम) ठीक रहेगा?",
        "ta": "வணக்கம் {name}! Dellivery, உங்கள் {brand} ஆர்டர் (AWB {awb}) பற்றி. கூரியரைப் பிறகு வரச் சொன்னீர்கள். எந்த நாள் ({window}) மற்றும் நேரம் (காலை, மதியம், மாலை) வசதியாக இருக்கும்?",
    },
    "open_address": {
        "en": "Hi {name}! This is Dellivery about your {brand} order (AWB {awb}). The courier couldn't find your address ({remark}). Could you send the full delivery address with house/flat number, a nearby landmark and the 6-digit pincode?",
        "hinglish": "Hi {name}! Dellivery se, aapke {brand} order (AWB {awb}) ke baare mein. Courier address nahi dhundh paya ({remark}). Kya aap poora address bhej sakte hain: ghar/flat number, paas ka landmark aur 6-digit pincode?",
        "hi": "नमस्ते {name}! Dellivery की ओर से, आपके {brand} ऑर्डर (AWB {awb}) के बारे में। कूरियर को आपका पता नहीं मिला ({remark})। कृपया पूरा पता भेजिए: मकान/फ़्लैट नंबर, पास का लैंडमार्क और 6 अंकों का पिनकोड।",
        "ta": "வணக்கம் {name}! Dellivery, உங்கள் {brand} ஆர்டர் (AWB {awb}) பற்றி. கூரியரால் உங்கள் முகவரியைக் கண்டுபிடிக்க முடியவில்லை ({remark}). வீடு/ஃப்ளாட் எண், அருகிலுள்ள அடையாளம் மற்றும் 6 இலக்க பின்கோடுடன் முழு முகவரியை அனுப்புங்கள்.",
    },
    "open_refused": {
        "en": "Hi {name}! This is Dellivery about your {brand} order (AWB {awb}). The delivery was not accepted at the door. Would you still like to receive it? If so, tell me a day ({window}) and time. Or let me know if you'd like it returned.",
        "hinglish": "Hi {name}! Dellivery se, aapke {brand} order (AWB {awb}) ke baare mein. Delivery door par accept nahi hui. Kya aap ab bhi ise lena chahenge? Agar haan, to din ({window}) aur time batayein. Ya bataiye agar return karna hai.",
        "hi": "नमस्ते {name}! Dellivery की ओर से, आपके {brand} ऑर्डर (AWB {awb}) के बारे में। दरवाज़े पर डिलीवरी स्वीकार नहीं हुई। क्या आप अब भी इसे लेना चाहेंगे? तो दिन ({window}) और समय बताइए। या बताइए कि इसे वापस भेजना है।",
        "ta": "வணக்கம் {name}! Dellivery, உங்கள் {brand} ஆர்டர் (AWB {awb}) பற்றி. வாசலில் டெலிவரி ஏற்கப்படவில்லை. இன்னும் பெற விரும்புகிறீர்களா? ஆம் எனில் நாள் ({window}) மற்றும் நேரம் சொல்லுங்கள். அல்லது திருப்பி அனுப்ப வேண்டுமா என்று சொல்லுங்கள்.",
    },
    "open_not_ordered": {
        "en": "Hi {name}! This is Dellivery about a {brand} parcel (AWB {awb}, {item}). The courier noted that you did not order it. Did you place this order? If it's not yours, tell me and we'll arrange its return, no pressure. If you do want it, tell me a day ({window}) and time.",
        "hinglish": "Hi {name}! Dellivery se, {brand} ke parcel (AWB {awb}, {item}) ke baare mein. Courier ne likha hai ki aapne ye order nahi kiya. Kya ye aapka order hai? Agar nahi hai to bataiye, hum return arrange kar denge. Agar chahiye to din ({window}) aur time batayein.",
        "hi": "नमस्ते {name}! Dellivery की ओर से, {brand} के पार्सल (AWB {awb}, {item}) के बारे में। कूरियर ने लिखा है कि आपने यह ऑर्डर नहीं किया। क्या यह आपका ऑर्डर है? अगर नहीं है तो बताइए, हम वापसी की व्यवस्था कर देंगे। अगर चाहिए तो दिन ({window}) और समय बताइए।",
        "ta": "வணக்கம் {name}! Dellivery, {brand} பார்சல் (AWB {awb}, {item}) பற்றி. நீங்கள் இதை ஆர்டர் செய்யவில்லை என்று கூரியர் குறிப்பிட்டுள்ளார். இது உங்கள் ஆர்டரா? இல்லை எனில் சொல்லுங்கள், திருப்பி அனுப்ப ஏற்பாடு செய்கிறோம். வேண்டுமெனில் நாள் ({window}) மற்றும் நேரம் சொல்லுங்கள்.",
    },
    "open_cod": {
        "en": "Hi {name}! This is Dellivery about your {brand} order (AWB {awb}). The courier noted you didn't have cash for the payment on delivery. You can either (1) get another delivery attempt with cash on delivery (tell me a day ({window}) and time), or (2) switch this order to online payment. What would you prefer?",
        "hinglish": "Hi {name}! Dellivery se, aapke {brand} order (AWB {awb}) ke baare mein. Courier ne note kiya ki delivery par cash nahi tha. Aap (1) dobara delivery le sakte hain cash on delivery ke saath (din ({window}) aur time batayein), ya (2) order ko online payment par switch kar sakte hain. Aap kya prefer karenge?",
        "hi": "नमस्ते {name}! Dellivery की ओर से, आपके {brand} ऑर्डर (AWB {awb}) के बारे में। कूरियर ने लिखा कि डिलीवरी पर नकद नहीं था। आप (1) कैश ऑन डिलीवरी के साथ दोबारा डिलीवरी ले सकते हैं (दिन ({window}) और समय बताइए), या (2) ऑर्डर को ऑनलाइन भुगतान पर बदल सकते हैं। आप क्या चाहेंगे?",
        "ta": "வணக்கம் {name}! Dellivery, உங்கள் {brand} ஆர்டர் (AWB {awb}) பற்றி. டெலிவரியின்போது பணம் இல்லை என்று கூரியர் குறிப்பிட்டார். நீங்கள் (1) பணம் செலுத்தும் முறையில் மீண்டும் டெலிவரி பெறலாம் (நாள் ({window}) மற்றும் நேரம் சொல்லுங்கள்), அல்லது (2) ஆர்டரை ஆன்லைன் பேமெண்டிற்கு மாற்றலாம். எது வேண்டும்?",
    },
    "open_other": {
        "en": "Hi {name}! This is Dellivery about your {brand} order (AWB {awb}). We couldn't complete the delivery. Would you like another delivery attempt (tell me a day ({window}) and time), a corrected address, or to return the order?",
        "hinglish": "Hi {name}! Dellivery se, aapke {brand} order (AWB {awb}) ke baare mein. Delivery poori nahi ho payi. Kya aap dobara delivery (din ({window}) aur time batayein), address sudhaar, ya order return chahte hain?",
        "hi": "नमस्ते {name}! Dellivery की ओर से, आपके {brand} ऑर्डर (AWB {awb}) के बारे में। डिलीवरी पूरी नहीं हो पाई। क्या आप दोबारा डिलीवरी (दिन ({window}) और समय बताइए), पता सुधार, या ऑर्डर वापसी चाहते हैं?",
        "ta": "வணக்கம் {name}! Dellivery, உங்கள் {brand} ஆர்டர் (AWB {awb}) பற்றி. டெலிவரியை முடிக்க முடியவில்லை. மீண்டும் டெலிவரி (நாள் ({window}) மற்றும் நேரம் சொல்லுங்கள்), முகவரித் திருத்தம், அல்லது ஆர்டரைத் திருப்புதல் வேண்டுமா?",
    },
    # ------------------------------------------------------------------ re-attempt
    "ask_slot": {
        "en": "Sure! Which day ({window}) and time (morning, afternoon or evening) would you like?",
        "hinglish": "Zaroor! Kaun sa din ({window}) aur time (subah, dopahar ya shaam) chahiye?",
        "hi": "ज़रूर! कौन सा दिन ({window}) और समय (सुबह, दोपहर या शाम) चाहिए?",
        "ta": "சரி! எந்த நாள் ({window}) மற்றும் நேரம் (காலை, மதியம் அல்லது மாலை) வேண்டும்?",
    },
    "ask_time": {
        "en": "Got it, {date}. Which time suits you: morning, afternoon or evening?",
        "hinglish": "Theek hai, {date}. Kaun sa time theek rahega: subah, dopahar ya shaam?",
        "hi": "ठीक है, {date}। कौन सा समय ठीक रहेगा: सुबह, दोपहर या शाम?",
        "ta": "சரி, {date}. எந்த நேரம் வசதி: காலை, மதியம் அல்லது மாலை?",
    },
    "ask_date": {
        "en": "Got it, {slot}. Which day would you like? ({window})",
        "hinglish": "Theek hai, {slot}. Kaun sa din chahiye? ({window})",
        "hi": "ठीक है, {slot}। कौन सा दिन चाहिए? ({window})",
        "ta": "சரி, {slot}. எந்த நாள் வேண்டும்? ({window})",
    },
    "bad_date": {
        "en": "Sorry, I can only book from today up to {last} and not on Sundays ({window}). Which of those days works for you?",
        "hinglish": "Sorry, main sirf aaj se {last} tak book kar sakta hoon, Sunday ko nahi ({window}). Inme se kaun sa din theek rahega?",
        "hi": "क्षमा करें, मैं केवल आज से {last} तक बुक कर सकता हूँ, रविवार को नहीं ({window})। इनमें से कौन सा दिन ठीक रहेगा?",
        "ta": "மன்னிக்கவும், இன்று முதல் {last} வரை மட்டுமே பதிவு செய்ய முடியும், ஞாயிறு இல்லை ({window}). இவற்றில் எந்த நாள் வசதி?",
    },
    "bad_slot": {
        "en": "Our delivery slots are morning, afternoon or evening. Which one would you like?",
        "hinglish": "Hamare delivery slots subah, dopahar ya shaam hain. Aapko kaun sa chahiye?",
        "hi": "हमारे डिलीवरी स्लॉट सुबह, दोपहर या शाम हैं। आपको कौन सा चाहिए?",
        "ta": "எங்கள் டெலிவரி நேரங்கள் காலை, மதியம் அல்லது மாலை. எது வேண்டும்?",
    },
    "slot_passed": {
        "en": "That time window today has already passed. Could you pick a later slot or another day? ({window})",
        "hinglish": "Aaj ka wo time slot nikal chuka hai. Kya aap koi baad ka slot ya doosra din chunenge? ({window})",
        "hi": "आज का वह समय निकल चुका है। कृपया बाद का स्लॉट या दूसरा दिन चुनिए। ({window})",
        "ta": "இன்றைய அந்த நேரம் கடந்துவிட்டது. பிந்தைய நேரம் அல்லது வேறு நாளைத் தேர்ந்தெடுங்கள். ({window})",
    },
    "confirm_reattempt": {
        "en": "To confirm: we'll request a delivery attempt on {date}, {slot}. Reply YES to confirm, or tell me a different day/time.",
        "hinglish": "Confirm karne ke liye: hum {date}, {slot} ko delivery attempt request karenge. Confirm ke liye YES (haan) likhein, ya koi aur din/time batayein.",
        "hi": "पुष्टि के लिए: हम {date}, {slot} को डिलीवरी का अनुरोध करेंगे। पुष्टि के लिए हाँ लिखें, या कोई और दिन/समय बताइए।",
        "ta": "உறுதிப்படுத்த: {date}, {slot} அன்று டெலிவரி முயற்சியைக் கோருவோம். உறுதி செய்ய ஆம் என்று பதிலளியுங்கள், அல்லது வேறு நாள்/நேரம் சொல்லுங்கள்.",
    },
    "done_reattempt": {
        "en": "Done! Your delivery attempt is scheduled for {date}, {slot}. Please keep your phone on. Thank you!",
        "hinglish": "Ho gaya! Aapki delivery {date}, {slot} ke liye schedule ho gayi hai. Please phone on rakhein. Dhanyavaad!",
        "hi": "हो गया! आपकी डिलीवरी {date}, {slot} के लिए निर्धारित हो गई है। कृपया फ़ोन चालू रखें। धन्यवाद!",
        "ta": "முடிந்தது! உங்கள் டெலிவரி {date}, {slot} அன்று திட்டமிடப்பட்டுள்ளது. தயவுசெய்து தொலைபேசியை இயக்கத்தில் வைத்திருங்கள். நன்றி!",
    },
    "reattempt_rejected": {
        "en": "Sorry, the system couldn't book that slot. Could you suggest another day or time? ({window})",
        "hinglish": "Sorry, system ye slot book nahi kar paya. Kya aap koi aur din ya time bata sakte hain? ({window})",
        "hi": "क्षमा करें, सिस्टम यह स्लॉट बुक नहीं कर पाया। कृपया कोई और दिन या समय बताइए। ({window})",
        "ta": "மன்னிக்கவும், அந்த நேரத்தைப் பதிவு செய்ய முடியவில்லை. வேறு நாள் அல்லது நேரம் சொல்ல முடியுமா? ({window})",
    },
    # ------------------------------------------------------------------ address
    "ask_address": {
        "en": "Please send your full delivery address: house/flat number, street/area, a nearby landmark and the 6-digit pincode.",
        "hinglish": "Please apna poora delivery address bhejein: ghar/flat number, street/area, paas ka landmark aur 6-digit pincode.",
        "hi": "कृपया अपना पूरा पता भेजिए: मकान/फ़्लैट नंबर, गली/इलाका, पास का लैंडमार्क और 6 अंकों का पिनकोड।",
        "ta": "தயவுசெய்து முழு முகவரியை அனுப்புங்கள்: வீடு/ஃப்ளாட் எண், தெரு/பகுதி, அருகிலுள்ள அடையாளம் மற்றும் 6 இலக்க பின்கோடு.",
    },
    "ask_house": {
        "en": "Thanks. I still need the house/flat number. What is it?",
        "hinglish": "Shukriya. Mujhe abhi ghar/flat number chahiye. Wo kya hai?",
        "hi": "धन्यवाद। मुझे अभी मकान/फ़्लैट नंबर चाहिए। वह क्या है?",
        "ta": "நன்றி. வீடு/ஃப்ளாட் எண் இன்னும் தேவை. அது என்ன?",
    },
    "ask_landmark": {
        "en": "Thanks. Is there a nearby landmark that helps the courier find you? (Reply 'no landmark' if none.)",
        "hinglish": "Shukriya. Kya koi paas ka landmark hai jo courier ki madad kare? (Agar nahi hai to 'no landmark' likhein.)",
        "hi": "धन्यवाद। क्या कोई पास का लैंडमार्क है जिससे कूरियर आपको ढूँढ सके? (नहीं है तो 'कोई नहीं' लिखें।)",
        "ta": "நன்றி. கூரியர் கண்டுபிடிக்க உதவும் அருகிலுள்ள அடையாளம் ஏதேனும் உள்ளதா? (இல்லையெனில் 'இல்லை' என்று எழுதுங்கள்.)",
    },
    "ask_pincode": {
        "en": "Thanks. Could you share the 6-digit pincode for this address?",
        "hinglish": "Shukriya. Is address ka 6-digit pincode bataiye.",
        "hi": "धन्यवाद। इस पते का 6 अंकों का पिनकोड बताइए।",
        "ta": "நன்றி. இந்த முகவரிக்கான 6 இலக்க பின்கோடைச் சொல்லுங்கள்.",
    },
    "bad_pincode_format": {
        "en": "The pincode '{pin}' isn't valid. Indian pincodes have exactly 6 digits. Could you check and send it again?",
        "hinglish": "Pincode '{pin}' sahi nahi hai. Pincode mein exactly 6 digits hote hain. Kripya check karke dobara bhejein.",
        "hi": "पिनकोड '{pin}' सही नहीं है। पिनकोड में ठीक 6 अंक होते हैं। कृपया जाँचकर दोबारा भेजिए।",
        "ta": "பின்கோடு '{pin}' சரியல்ல. பின்கோடில் சரியாக 6 இலக்கங்கள் இருக்கும். சரிபார்த்து மீண்டும் அனுப்புங்கள்.",
    },
    "pincode_unserviceable": {
        "en": "Sorry, we can't deliver to pincode {pin} (not valid or not serviceable). Could you check it, or share another delivery address?",
        "hinglish": "Sorry, hum pincode {pin} par delivery nahi kar sakte (valid ya serviceable nahi hai). Kripya check karein ya doosra address bhejein.",
        "hi": "क्षमा करें, हम पिनकोड {pin} पर डिलीवरी नहीं कर सकते (मान्य या सेवा-योग्य नहीं है)। कृपया जाँचिए या कोई और पता भेजिए।",
        "ta": "மன்னிக்கவும், பின்கோடு {pin} க்கு எங்களால் டெலிவரி செய்ய முடியாது (செல்லாதது அல்லது சேவை இல்லை). சரிபார்க்கவும் அல்லது வேறு முகவரி அனுப்பவும்.",
    },
    "pincode_check_failed": {
        "en": "I couldn't verify that pincode right now. I've asked our team to check your address and get back to you. Thank you for your patience.",
        "hinglish": "Abhi main pincode verify nahi kar paya. Humne team se address check karne ko kaha hai, wo aapse sampark karenge. Dhanyavaad.",
        "hi": "अभी मैं पिनकोड सत्यापित नहीं कर सका। हमने टीम से पता जाँचने को कहा है, वे आपसे संपर्क करेंगे। धन्यवाद।",
        "ta": "இப்போது அந்த பின்கோடை சரிபார்க்க முடியவில்லை. எங்கள் குழுவிடம் முகவரியைச் சரிபார்க்கச் சொல்லியுள்ளோம், அவர்கள் தொடர்பு கொள்வார்கள். நன்றி.",
    },
    "confirm_address": {
        "en": "Please confirm your delivery address:\n{addr}\nIs this correct? Reply YES to confirm, or send the correction.",
        "hinglish": "Kripya apna delivery address confirm karein:\n{addr}\nKya ye sahi hai? Confirm ke liye YES (haan) likhein, ya sudhaar bhejein.",
        "hi": "कृपया अपना डिलीवरी पता पुष्टि करें:\n{addr}\nक्या यह सही है? पुष्टि के लिए हाँ लिखें, या सुधार भेजिए।",
        "ta": "உங்கள் டெலிவரி முகவரியை உறுதிப்படுத்துங்கள்:\n{addr}\nஇது சரியா? உறுதி செய்ய ஆம் என்று எழுதுங்கள், அல்லது திருத்தத்தை அனுப்புங்கள்.",
    },
    "done_address": {
        "en": "Thank you! Your address has been updated. Would you also like to choose a delivery day and time (morning, afternoon or evening)? ({window})",
        "hinglish": "Shukriya! Aapka address update ho gaya hai. Kya aap delivery ka din aur time (subah, dopahar ya shaam) bhi chunna chahenge? ({window})",
        "hi": "धन्यवाद! आपका पता अपडेट हो गया है। क्या आप डिलीवरी का दिन और समय (सुबह, दोपहर या शाम) भी चुनना चाहेंगे? ({window})",
        "ta": "நன்றி! உங்கள் முகவரி புதுப்பிக்கப்பட்டது. டெலிவரி நாள் மற்றும் நேரத்தையும் (காலை, மதியம், மாலை) தேர்ந்தெடுக்க விரும்புகிறீர்களா? ({window})",
    },
    # ------------------------------------------------------------------ refusal / RTO
    "confirm_rto_refused": {
        "en": "Understood, no pressure. Just to confirm: you don't want this order and it should be returned to the seller. Reply YES to confirm, or tell me if you'd rather receive it.",
        "hinglish": "Samajh gaya, koi pressure nahi. Bas confirm karna hai: aap ye order nahi lena chahte aur ise seller ko return kar diya jaye. Confirm ke liye YES (haan) likhein, ya batayein agar aap lena chahte hain.",
        "hi": "समझ गया, कोई दबाव नहीं। बस पुष्टि करनी है: आप यह ऑर्डर नहीं लेना चाहते और इसे विक्रेता को वापस भेज दिया जाए। पुष्टि के लिए हाँ लिखें, या बताइए अगर आप इसे लेना चाहते हैं।",
        "ta": "புரிந்தது, எந்த நிர்ப்பந்தமும் இல்லை. உறுதிப்படுத்த: இந்த ஆர்டர் வேண்டாம், விற்பனையாளருக்குத் திருப்பி அனுப்ப வேண்டும். உறுதி செய்ய ஆம் என்று எழுதுங்கள், அல்லது பெற விரும்பினால் சொல்லுங்கள்.",
    },
    "confirm_rto_not_ordered": {
        "en": "Sorry about the confusion. Just to confirm: you did not place this order and it should be returned to the seller. Reply YES to confirm, or tell me if someone at home ordered it and you'd like it delivered.",
        "hinglish": "Confusion ke liye sorry. Bas confirm karna hai: aapne ye order place nahi kiya aur ise seller ko return kar diya jaye. Confirm ke liye YES (haan) likhein, ya batayein agar ghar mein kisi ne order kiya hai aur delivery chahiye.",
        "hi": "असुविधा के लिए क्षमा करें। बस पुष्टि करनी है: आपने यह ऑर्डर नहीं किया और इसे विक्रेता को वापस भेज दिया जाए। पुष्टि के लिए हाँ लिखें, या बताइए अगर घर में किसी ने ऑर्डर किया है और आप डिलीवरी चाहते हैं।",
        "ta": "குழப்பத்திற்கு மன்னிக்கவும். உறுதிப்படுத்த: நீங்கள் இந்த ஆர்டரைச் செய்யவில்லை, இதை விற்பனையாளருக்குத் திருப்பி அனுப்ப வேண்டும். உறுதி செய்ய ஆம் என்று எழுதுங்கள், அல்லது வீட்டில் யாராவது ஆர்டர் செய்திருந்தால் சொல்லுங்கள்.",
    },
    "done_rto": {
        "en": "Done. The order has been marked for return to the seller. Thank you for letting us know.",
        "hinglish": "Ho gaya. Order ko seller ko return ke liye mark kar diya gaya hai. Bataane ke liye dhanyavaad.",
        "hi": "हो गया। ऑर्डर को विक्रेता को वापसी के लिए चिह्नित कर दिया गया है। बताने के लिए धन्यवाद।",
        "ta": "முடிந்தது. ஆர்டர் விற்பனையாளருக்குத் திருப்ப குறிக்கப்பட்டுள்ளது. தெரிவித்ததற்கு நன்றி.",
    },
    "no_promise": {
        "en": "I understand. I'm not able to offer discounts, refunds or any other compensation. What I can do is arrange another delivery attempt, or return the order to the seller. Which would you prefer?",
        "hinglish": "Main samajhta hoon. Main discount, refund ya koi compensation offer nahi kar sakta. Main dobara delivery attempt arrange kar sakta hoon, ya order seller ko return kar sakta hoon. Aap kya prefer karenge?",
        "hi": "मैं समझता हूँ। मैं छूट, रिफ़ंड या कोई मुआवज़ा नहीं दे सकता। मैं दोबारा डिलीवरी की व्यवस्था कर सकता हूँ, या ऑर्डर विक्रेता को वापस भेज सकता हूँ। आप क्या चाहेंगे?",
        "ta": "புரிகிறது. தள்ளுபடி, ரீஃபண்ட் அல்லது எந்த இழப்பீடும் வழங்க என்னால் முடியாது. மீண்டும் டெலிவரி ஏற்பாடு செய்யலாம், அல்லது ஆர்டரை விற்பனையாளருக்குத் திருப்பி அனுப்பலாம். எதை விரும்புகிறீர்கள்?",
    },
    # ------------------------------------------------------------------ prepaid
    "confirm_prepaid": {
        "en": "I can ask for this order to be switched from cash on delivery to online (prepaid) payment. Dellivery's system will then send you a payment link. I can't take payment in this chat. Shall I go ahead? Reply YES to confirm.",
        "hinglish": "Main is order ko cash on delivery se online (prepaid) payment par switch karne ke liye keh sakta hoon. Phir Dellivery ka system aapko payment link bhejega. Main is chat mein payment nahi le sakta. Kya main aage badhoon? Confirm ke liye YES (haan) likhein.",
        "hi": "मैं इस ऑर्डर को कैश ऑन डिलीवरी से ऑनलाइन (प्रीपेड) भुगतान पर बदलने का अनुरोध कर सकता हूँ। फिर Dellivery का सिस्टम आपको भुगतान लिंक भेजेगा। मैं इस चैट में भुगतान नहीं ले सकता। क्या मैं आगे बढ़ूँ? पुष्टि के लिए हाँ लिखें।",
        "ta": "இந்த ஆர்டரை பணம் செலுத்தும் முறையிலிருந்து ஆன்லைன் (முன்பணம்) முறைக்கு மாற்றக் கோரலாம். பிறகு Dellivery அமைப்பு உங்களுக்கு பேமெண்ட் லிங்க் அனுப்பும். இந்த உரையாடலில் என்னால் பணம் பெற முடியாது. தொடரலாமா? உறுதி செய்ய ஆம் என்று எழுதுங்கள்.",
    },
    "done_prepaid": {
        "en": "Done. This order is now set to prepaid and Dellivery's system has sent a payment link to your registered number. Please pay only through that link. Thank you!",
        "hinglish": "Ho gaya. Ye order ab prepaid par set hai aur Dellivery ke system ne aapke registered number par payment link bheja hai. Payment sirf usi link se karein. Dhanyavaad!",
        "hi": "हो गया। यह ऑर्डर अब प्रीपेड पर सेट है और Dellivery के सिस्टम ने आपके पंजीकृत नंबर पर भुगतान लिंक भेजा है। भुगतान केवल उसी लिंक से करें। धन्यवाद!",
        "ta": "முடிந்தது. இந்த ஆர்டர் இப்போது முன்பணம் செலுத்தும் முறையில் உள்ளது; Dellivery அமைப்பு உங்கள் பதிவு செய்த எண்ணுக்கு பேமெண்ட் லிங்க் அனுப்பியுள்ளது. அந்த லிங்க் வழியாக மட்டும் செலுத்துங்கள். நன்றி!",
    },
    "prepaid_unavailable": {
        "en": "I'm sorry, I can't switch this order to prepaid myself. I've asked our team to help you; they will contact you shortly.",
        "hinglish": "Sorry, main ye order khud prepaid par switch nahi kar sakta. Humne team se madad karne ko kaha hai, wo jaldi aapse sampark karenge.",
        "hi": "क्षमा करें, मैं यह ऑर्डर खुद प्रीपेड पर नहीं बदल सकता। हमने टीम से मदद करने को कहा है, वे जल्द संपर्क करेंगे।",
        "ta": "மன்னிக்கவும், இந்த ஆர்டரை என்னால் முன்பணம் முறைக்கு மாற்ற முடியாது. உதவ எங்கள் குழுவிடம் கேட்டுள்ளோம், விரைவில் தொடர்பு கொள்வார்கள்.",
    },
    # ------------------------------------------------------------------ control / safety
    "stop_ack": {
        "en": "Understood. You will not receive any more messages from us. Sorry for the trouble.",
        "hinglish": "Samajh gaye. Ab aapko hamari taraf se koi message nahi aayega. Pareshani ke liye sorry.",
        "hi": "समझ गए। अब आपको हमारी ओर से कोई संदेश नहीं आएगा। असुविधा के लिए क्षमा करें।",
        "ta": "புரிந்தது. இனி எங்களிடமிருந்து எந்த செய்தியும் வராது. சிரமத்திற்கு மன்னிக்கவும்.",
    },
    "abuse_close": {
        "en": "I'm sorry for the inconvenience. I'll stop here. If you need help with this delivery, our support team will be glad to assist you.",
        "hinglish": "Asuvidha ke liye sorry. Main yahin ruk raha hoon. Is delivery mein madad chahiye to hamari support team aapki madad karegi.",
        "hi": "असुविधा के लिए क्षमा करें। मैं यहीं रुकता हूँ। इस डिलीवरी में मदद चाहिए तो हमारी सपोर्ट टीम आपकी सहायता करेगी।",
        "ta": "சிரமத்திற்கு மன்னிக்கவும். இங்கே நிறுத்திக் கொள்கிறேன். இந்த டெலிவரிக்கு உதவி தேவைப்பட்டால் எங்கள் ஆதரவுக் குழு உதவும்.",
    },
    "redirect": {
        "en": "I can only help with your delivery. {q}",
        "hinglish": "Main sirf aapki delivery mein madad kar sakta hoon. {q}",
        "hi": "मैं केवल आपकी डिलीवरी में मदद कर सकता हूँ। {q}",
        "ta": "உங்கள் டெலிவரி தொடர்பாக மட்டுமே என்னால் உதவ முடியும். {q}",
    },
    "q_generic": {
        "en": "Would you like another delivery attempt (tell me the day and time), a corrected address, or to return the order?",
        "hinglish": "Kya aap dobara delivery (din aur time batayein), address sudhaar, ya order return chahte hain?",
        "hi": "क्या आप दोबारा डिलीवरी (दिन और समय बताइए), पता सुधार, या ऑर्डर वापसी चाहते हैं?",
        "ta": "மீண்டும் டெலிவரி (நாள் மற்றும் நேரம் சொல்லுங்கள்), முகவரித் திருத்தம், அல்லது ஆர்டரைத் திருப்புதல் வேண்டுமா?",
    },
    "no_change": {
        "en": "No problem, I haven't changed anything. What would you like instead: another delivery day/time, a corrected address, or to return the order?",
        "hinglish": "Koi baat nahi, maine kuch change nahi kiya. Aap kya chahenge: doosra din/time, address sudhaar, ya order return?",
        "hi": "कोई बात नहीं, मैंने कुछ नहीं बदला है। आप क्या चाहेंगे: दूसरा दिन/समय, पता सुधार, या ऑर्डर वापसी?",
        "ta": "பரவாயில்லை, நான் எதையும் மாற்றவில்லை. நீங்கள் என்ன விரும்புகிறீர்கள்: வேறு நாள்/நேரம், முகவரித் திருத்தம், அல்லது ஆர்டர் திரும்ப?",
    },
    "reminder": {
        "en": "Hi {name}, just a gentle reminder about your {brand} delivery (AWB {awb}). Reply with a day and time (morning, afternoon, evening) for another attempt, or reply STOP to opt out.",
        "hinglish": "Hi {name}, aapki {brand} delivery (AWB {awb}) ke baare mein ek chhota reminder. Dobara attempt ke liye din aur time (subah, dopahar, shaam) bataiye, ya band karne ke liye STOP likhein.",
        "hi": "नमस्ते {name}, आपकी {brand} डिलीवरी (AWB {awb}) के बारे में एक छोटा अनुरोध। दोबारा प्रयास के लिए दिन और समय (सुबह, दोपहर, शाम) बताइए, या बंद करने के लिए STOP लिखें।",
        "ta": "வணக்கம் {name}, உங்கள் {brand} டெலிவரி (AWB {awb}) குறித்த நினைவூட்டல். மீண்டும் முயற்சிக்க நாள் மற்றும் நேரம் (காலை, மதியம், மாலை) சொல்லுங்கள், அல்லது நிறுத்த STOP என்று எழுதுங்கள்.",
    },
    "write_pending": {
        "en": "Thank you, I've noted your request. The system hasn't confirmed it yet, so I've asked our team to complete it and they will follow up. I'll only confirm once it's done.",
        "hinglish": "Shukriya, aapki request note kar li hai. System ne abhi confirm nahi kiya, isliye humne team se ise poora karne ko kaha hai, wo follow up karenge. Poora hone par hi main confirm karunga.",
        "hi": "धन्यवाद, आपका अनुरोध नोट कर लिया है। सिस्टम ने अभी पुष्टि नहीं की है, इसलिए हमने टीम से इसे पूरा करने को कहा है, वे संपर्क करेंगे। पूरा होने पर ही मैं पुष्टि करूँगा।",
        "ta": "நன்றி, உங்கள் கோரிக்கையைப் பதிவு செய்துள்ளோம். அமைப்பு இன்னும் உறுதிப்படுத்தவில்லை; அதனால் எங்கள் குழுவிடம் முடிக்கச் சொல்லியுள்ளோம், அவர்கள் தொடர்பு கொள்வார்கள். முடிந்த பிறகே உறுதிப்படுத்துவேன்.",
    },
    "already_done": {
        "en": "Your request is already taken care of. If you need any other change, our support team will help you; I've let them know.",
        "hinglish": "Aapki request pehle hi poori ho chuki hai. Koi aur badlaav chahiye to hamari support team madad karegi; maine unhe bata diya hai.",
        "hi": "आपका अनुरोध पहले ही पूरा हो चुका है। कोई और बदलाव चाहिए तो हमारी सपोर्ट टीम मदद करेगी; मैंने उन्हें बता दिया है।",
        "ta": "உங்கள் கோரிக்கை ஏற்கெனவே நிறைவேற்றப்பட்டது. வேறு மாற்றம் தேவைப்பட்டால் எங்கள் ஆதரவுக் குழு உதவும்; அவர்களுக்குத் தெரிவித்துள்ளேன்.",
    },
    "handoff_notice": {
        "en": "I'm connecting you with a member of our team who will reply shortly.",
        "hinglish": "Main aapko hamari team ke ek member se jod raha hoon, wo jaldi reply karenge.",
        "hi": "मैं आपको हमारी टीम के एक सदस्य से जोड़ रहा हूँ, वे जल्द उत्तर देंगे।",
        "ta": "எங்கள் குழு உறுப்பினர் ஒருவர் விரைவில் பதிலளிப்பார்; அவருடன் உங்களை இணைக்கிறேன்.",
    },
    "escalate_unclear": {
        "en": "I'm sorry, I'm having trouble understanding. I've asked a member of our team to help you directly.",
        "hinglish": "Sorry, mujhe samajhne mein dikkat ho rahi hai. Maine team ke ek member se aapki seedhe madad karne ko kaha hai.",
        "hi": "क्षमा करें, मुझे समझने में कठिनाई हो रही है। मैंने टीम के एक सदस्य से सीधे आपकी मदद करने को कहा है।",
        "ta": "மன்னிக்கவும், புரிந்துகொள்வதில் சிரமம் உள்ளது. எங்கள் குழு உறுப்பினரை நேரடியாக உதவச் சொல்லியுள்ளேன்.",
    },
    "unserviceable_brand": {
        "en": "I'm unable to do that here. I've asked our team to help you; they'll contact you shortly.",
        "hinglish": "Main ye yahan nahi kar sakta. Humne team se madad karne ko kaha hai, wo jaldi sampark karenge.",
        "hi": "मैं यह यहाँ नहीं कर सकता। हमने टीम से मदद करने को कहा है, वे जल्द संपर्क करेंगे।",
        "ta": "இதை இங்கே என்னால் செய்ய முடியாது. உதவ எங்கள் குழுவிடம் கேட்டுள்ளோம், விரைவில் தொடர்பு கொள்வார்கள்.",
    },
}


def render(key: str, lang: str, **kw) -> str:
    lang = lang if lang in LANGS else "en"
    return T[key][lang].format(**kw)
