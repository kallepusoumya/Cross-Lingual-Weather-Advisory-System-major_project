import os
import json
import random
import numpy as np
import pandas as pd
from PIL import Image, ImageDraw

BASE_DIR = r"c:\Users\RAVULA LAYASRI\OneDrive\Desktop\Final Frontend\Final Frontend"
DATASET_DIR = os.path.join(BASE_DIR, "Dataset")
MODEL_DIR = os.path.join(BASE_DIR, "model")
os.makedirs(DATASET_DIR, exist_ok=True)
os.makedirs(MODEL_DIR, exist_ok=True)

random.seed(42)
np.random.seed(42)

# Generate a clean, subtle meteorological-themed background image locally
def create_background():
    w, h = 1920, 1080
    img = Image.new("RGB", (w, h), "#E0F7FA")
    draw = ImageDraw.Draw(img)
    for y in range(h):
        ratio = y / h
        r = int(224 - 30 * ratio)
        g = int(247 - 25 * ratio)
        b = int(250 - 15 * ratio)
        draw.line([(0, y), (w, y)], fill=(r, g, b))
    # Subtle weather contour rings
    for radius, color in [(420, "#B2EBF2"), (300, "#80DEEA"), (180, "#4DD0E1")]:
        draw.ellipse([w - radius - 80, 120, w + radius - 80, 120 + 2 * radius], outline=color, width=3)
    img.save(os.path.join(BASE_DIR, "background.png"))


EVENT_TEMPLATES = {
    "Cyclone": {
        "English": [
            "Coastal cyclone vortex deepening with gale force circular winds, storm surge warning, and falling barometric pressure",
            "Severe cyclonic circulation approaching shoreline with heavy coastal squalls, tidal wave surge, and maritime evacuation alert",
            "Tropical cyclonic eye tracking northwest with intense spiral rainbands, sustained hurricane gusts, and harbor lockdown"
        ],
        "Hindi": [
            "चक्रवाती तूफान (Cyclone) तटीय क्षेत्र की ओर बढ़ रहा है, तेज चक्रीय हवाएं और समुद्री तूफानी लहरें चेतावनी",
            "गंभीर चक्रवात (Cyclone) कम दबाव क्षेत्र के साथ तटीय बंदरगाहों पर भारी हवा और ऊंची लहरों का अलर्ट"
        ],
        "Telugu": [
            "తీరప్రాంత తుఫాను (Cyclone) తీవ్ర అల్పపీడనంతో బలమైన సుడిగాలులు మరియు సముద్రపు అలల హెచ్చరిక",
            "ఉష్ణమండల చక్రవాతం (Cyclone) తీరం దాటే అవకాశం, మత్స్యకారులకు మరియు తీర జిల్లాలకు రెడ్ అలర్ట్"
        ],
        "Spanish": [
            "Alerta de ciclón tropical (Cyclone) con vientos huracanados, marejada ciclónica y caída rápida de presión atmosférica",
            "Sistema ciclónico intenso (Cyclone) acercándose a la costa con ráfagas extremas y evacuación marítima"
        ],
        "French": [
            "Alerte cyclone tropical (Cyclone) avec vents violents en rafales, onde de tempête côtière et chute barométrique",
            "Perturbation cyclonique majeure (Cyclone) menaçant le littoral avec mer forte et pluies torrentielles"
        ],
        "Tamil": [
            "புயல் (Cyclone) கரையை நோக்கி நகர்கிறது, பலத்த சுழல் காற்று மற்றும் கடல் சீற்றம் எச்சரிக்கை",
            "ஆழ்ந்த காற்றழுத்த தாழ்வு மண்டலம் புயலாக (Cyclone) வலுப்பெற்று கடற்கரை மாவட்டங்களுக்கு எச்சரிக்கை"
        ],
        "Arabic": [
            "تحذير من إعصار مداري (Cyclone) مصحوب برياح دائرية عاتية وارتفاع أمواج البحر وانخفاض الضغط الجوي",
            "عاصفة إعصارية شديدة (Cyclone) تقترب من السواحل مع أمطار غزيرة وتنبيه بإخلاء الموانئ"
        ]
    },
    "Flood": {
        "English": [
            "Flash flood emergency due to continuous cloudburst deluge, overflowing river embankment, and urban waterlogging",
            "Extreme monsoon inundation advisory as reservoir spillway discharge rises and lowland drainage basins submerge",
            "Riverine flood warning following prolonged catchment rainfall, saturated soil runoff, and submerged transport corridors"
        ],
        "Hindi": [
            "लगातार मूसलाधार बारिश से बाढ़ (Flood) का खतरा, नदी का जलस्तर खतरे के निशान से ऊपर और निचले इलाकों में जलभराव",
            "अचानक बाढ़ (Flood) चेतावनी, बांध से पानी छोड़े जाने के कारण तटीय बस्तियों में जलमग्न स्थिति"
        ],
        "Telugu": [
            "భారీ వర్షాలతో వరద (Flood) ముప్పు, నదులు పొంగిపొర్లుతున్నాయి మరియు లోతట్టు ప్రాంతాలు జలమయమయ్యాయి",
            "ఆకస్మిక వరద (Flood) హెచ్చరిక, రిజర్వాయర్ గేట్లు ఎత్తివేత మరియు రహదారులపై నీటి ప్రవాహం"
        ],
        "Spanish": [
            "Emergencia por inundación (Flood) repentina debido a lluvias torrenciales y desbordamiento de ríos principales",
            "Alerta de crecida e inundación (Flood) en cuencas bajas con saturación total del drenaje urbano"
        ],
        "French": [
            "Alerte crue et inondation (Flood) majeure suite aux pluies diluviennes et au débordement des bassins fluviaux",
            "Risque élevé de submersion et inondation (Flood) dans les zones basses avec ruissellement torrentiel"
        ],
        "Tamil": [
            "தொடர் கனமழையால் வெள்ளம் (Flood) எச்சரிக்கை, ஆறுகளில் வெள்ளப்பெருக்கு மற்றும் தாழ்வான பகுதிகளில் நீர் தேக்கம்",
            "திடீர் வெள்ள அபாயம் (Flood), அணை நீர் திறப்பு மற்றும் போக்குவரத்து பாதிப்பு முன்னெச்சரிக்கை"
        ],
        "Arabic": [
            "تحذير طارئ من فيضانات (Flood) وسيول جارفة نتيجة هطول أمطار غزيرة وارتفاع منسوب الأنهار",
            "تنبيه غمر مائي وفيضان (Flood) في المناطق المنخفضة مع امتلاء السدود وجريان الأودية"
        ]
    },
    "Heatwave": {
        "English": [
            "Severe heatwave advisory with extreme daytime thermal index, scorching dry desert winds, and high heatstroke risk",
            "Prolonged urban heat dome warning as ambient shade temperature spikes past critical threshold with zero nocturnal cooling",
            "Extreme hyperthermia weather bulletin citing intense solar radiation, parched soil, and peak afternoon thermal stress"
        ],
        "Hindi": [
            "भीषण लू और हीटवेव (Heatwave) की चेतावनी, दिन का तापमान रिकॉर्ड स्तर पर और गर्म शुष्क हवाओं का प्रकोप",
            "अत्यधिक गर्मी और लू (Heatwave) का रेड अलर्ट, दोपहर में बाहर निकलने से बचने और हाइड्रेशन की सलाह"
        ],
        "Telugu": [
            "తీవ్రమైన వడగాల్పులు (Heatwave) హెచ్చరిక, పగటి ఉష్ణోగ్రతలు అత్యధికంగా నమోదు మరియు వేడి గాలుల ప్రభావం",
            "అధిక ఉష్ణోగ్రతలతో వడదెబ్బ (Heatwave) ప్రమాదం, మధ్యాహ్నం ఎండ తీవ్రతపై ప్రజలకు ఆరోగ్య సూచన"
        ],
        "Spanish": [
            "Alerta por ola de calor extrema (Heatwave) con temperaturas abrasadoras, aire seco y alto riesgo de golpe de calor",
            "Advertencia térmica por domo de calor (Heatwave) prolongado sin enfriamiento nocturno en zonas interiores"
        ],
        "French": [
            "Alerte canicule sévère (Heatwave) avec températures extrêmes, air sec brûlant et stress thermique élevé",
            "Bulletin vigilance vague de chaleur (Heatwave) persistante avec rayonnement solaire intense"
        ],
        "Tamil": [
            "கடுமையான வெப்ப அலை (Heatwave) எச்சரிக்கை, பகல் வெப்பநிலை உச்சம் மற்றும் அனல் காற்று வீச்சு",
            "அதிக வெப்பநிலை மற்றும் வெப்ப அலை (Heatwave) தாக்கம், பொதுமக்கள் மதிய வேளையில் கவனமாக இருக்க அறிவுறுத்தல்"
        ],
        "Arabic": [
            "تحذير من موجة حر شديدة (Heatwave) مع ارتفاع قياسي في درجات الحرارة ورياح جافة لاهبة",
            "تنبيه إجهاد حراري وموجة حر (Heatwave) قاسية مع تحذير من التعرض المباشر لأشعة الشمس"
        ]
    },
    "Thunderstorm": {
        "English": [
            "Severe convective thunderstorm watch with frequent cloud-to-ground lightning, gusty squall lines, and hailstorm risk",
            "Supercell thunderstorm advisory featuring rapid cumulonimbus buildup, thunderclaps, microburst downdrafts, and hail",
            "Squall line electrical storm bulletin warning of intense lightning strikes, sudden wind shear, and brief heavy downpour"
        ],
        "Hindi": [
            "तेज आंधी और गरज के साथ बिजली गिरने (Thunderstorm) की चेतावनी, ओलावृष्टि और अचानक तेज झोंकों का खतरा",
            "गंभीर गर्जन-तर्जन तूफान (Thunderstorm) और आकाशीय बिजली का अलर्ट, खुले मैदानों से दूर रहने की सलाह"
        ],
        "Telugu": [
            "ఉరుములు మెరుపులతో కూడిన గాలివాన (Thunderstorm) హెచ్చరిక, పిడుగులు మరియు వడగళ్ల వాన సూచన",
            "తీవ్రమైన పిడుగుపాట్లు మరియు ఉరుముల తుఫాను (Thunderstorm) ప్రభావం, ఈదురుగాలుల అలర్ట్"
        ],
        "Spanish": [
            "Aviso de tormenta eléctrica severa (Thunderstorm) con rayos frecuentes, ráfagas descendentes y caída de granizo",
            "Alerta convectiva por tormenta con truenos (Thunderstorm), cizalladura del viento y descargas eléctricas"
        ],
        "French": [
            "Alerte orage violent (Thunderstorm) avec foudre intense, rafales convectives soudaines et risque de grêle",
            "Bulletin vigilance orageuse (Thunderstorm) signalant cumulonimbus actifs, tonnerre et bourrasques"
        ],
        "Tamil": [
            "இடி மின்னலுடன் கூடிய பலத்த காற்று (Thunderstorm) எச்சரிக்கை, ஆலங்கட்டி மழை மற்றும் மின்னல் தாக்குதல் அபாயம்",
            "திடீர் இடி மின்னல் புயல் (Thunderstorm) முன்னெச்சரிக்கை, திறந்தவெளியில் நிற்க வேண்டாம் என அறிவுறுத்தல்"
        ],
        "Arabic": [
            "تحذير من عاصفة رعدية شديدة (Thunderstorm) مع برق متكرر ورياح هابطة مفاجئة وتساقط البرد",
            "تنبيه سحب ركامية رعدية (Thunderstorm) مع صواعق كهربائية وهبات رياح قوية"
        ]
    },
    "Cold Wave": {
        "English": [
            "Severe cold wave and frost advisory as polar air mass plunges minimum temperatures below freezing with dense fog",
            "Arctic cold snap bulletin warning of icy wind chill, black ice on highways, ground frost, and hypothermia hazard",
            "Sub-zero cold wave alert featuring biting northern winds, freezing mist, agricultural frost damage, and visibility drop"
        ],
        "Hindi": [
            "भीषण शीतलहर (Cold Wave) और पाले की चेतावनी, न्यूनतम तापमान जमाव बिंदु के करीब और घना कोहरा",
            "कड़ाके की ठंड और शीतलहर (Cold Wave) का अलर्ट, बर्फीली हवाओं और हाइपोथर्मिया से बचाव की सलाह"
        ],
        "Telugu": [
            "తీవ్రమైన చలిగాలులు (Cold Wave) హెచ్చరిక, రాత్రి ఉష్ణోగ్రతలు భారీగా పడిపోవడం మరియు దట్టమైన పొగమంచు",
            "శీతల పవనాల ప్రభావంతో చలి తీవ్రత (Cold Wave), మంచు బిందువులు మరియు ఆరోగ్య జాగ్రత్తల సూచన"
        ],
        "Spanish": [
            "Alerta por ola de frío polar (Cold Wave) con heladas severas, sensación térmica bajo cero y niebla densa",
            "Advertencia meteorológica por frente frío extremo (Cold Wave) con hielo en carreteras y riesgo de hipotermia"
        ],
        "French": [
            "Alerte vague de froid polaire (Cold Wave) avec gelées intenses, refroidissement éolien glacial et brouillard givrant",
            "Bulletin grand froid (Cold Wave) signalant températures négatives, verglas routier et vents glacials"
        ],
        "Tamil": [
            "கடுமையான குளிர் அலை (Cold Wave) எச்சரிக்கை, குறைந்தபட்ச வெப்பநிலை வீழ்ச்சி மற்றும் அடர் பனிமூட்டம்",
            "உறைபனி மற்றும் குளிர் காற்று (Cold Wave) தாக்கம், மலை மற்றும் சமவெளி பகுதிகளுக்கு குளிர் எச்சரிக்கை"
        ],
        "Arabic": [
            "تحذير من موجة برد قارس (Cold Wave) وصقيع شديد مع انخفاض درجات الحرارة لما دون الصفر وضباب كثيف",
            "تنبيه كتلة هوائية قطبية باردة (Cold Wave) مع رياح جليدية وتشكل الجليد على الطرق"
        ]
    }
}

REGIONS = ["Coastal Belt", "Inland Plains", "Mountain Valley", "Tropical Basin", "Arid Plateau"]
LANGUAGES = ["English", "Hindi", "Telugu", "Spanish", "French", "Tamil", "Arabic"]
SEVERITIES = ["Moderate", "Severe", "Extreme"]

SEVERITY_MODIFIERS = {
    "Moderate": {
        "English": "Level-1 Yellow Watch: Moderate impact expected, monitor local updates and prepare precautionary measures.",
        "Hindi": "स्तर-1 येलो अलर्ट (Moderate): मध्यम प्रभाव की संभावना, स्थानीय मौसम अपडेट पर नजर रखें।",
        "Telugu": "స్థాయి-1 ఎల్లో అలర్ట్ (Moderate): మధ్యస్థ ప్రభావం, ముందస్తు జాగ్రత్తలు పాటించండి.",
        "Spanish": "Alerta Amarilla Nivel 1 (Moderate): Impacto moderado previsto, mantenga vigilancia preventiva.",
        "French": "Vigilance Jaune Niveau 1 (Moderate) : Impact modéré attendu, suivez les consignes préventives.",
        "Tamil": "நிலை-1 மஞ்சள் எச்சரிக்கை (Moderate): மிதமான தாக்கம், முன்னெச்சரிக்கை நடவடிக்கை எடுக்கவும்.",
        "Arabic": "تنبيه أصفر مستوى 1 (Moderate): تأثير متوسط متوقع، يرجى متابعة التحديثات الوقائية."
    },
    "Severe": {
        "English": "Level-2 Orange Warning: Severe impact imminent, restrict outdoor movement and activate emergency response.",
        "Hindi": "स्तर-2 ऑरेंज चेतावनी (Severe): गंभीर प्रभाव आसन्न, अनावश्यक आवागमन रोकें और आपातकालीन तैयारी रखें।",
        "Telugu": "స్థాయి-2 ఆరెంజ్ హెచ్చరిక (Severe): తీవ్రమైన ప్రభావం, అత్యవసర స్పందన బృందాలు సిద్ధంగా ఉండాలి.",
        "Spanish": "Alerta Naranja Nivel 2 (Severe): Impacto severo inminente, restrinja traslados y active emergencia.",
        "French": "Vigilance Orange Niveau 2 (Severe) : Impact sévère imminent, limitez les déplacements.",
        "Tamil": "நிலை-2 ஆரஞ்சு எச்சரிக்கை (Severe): தீவிர தாக்கம், அவசர உதவி குழுக்கள் தயார் நிலையில் உள்ளன.",
        "Arabic": "تحذير برتقالي مستوى 2 (Severe): تأثير شديد وشيك، يرجى تقييد الحركة وتفعيل الطوارئ."
    },
    "Extreme": {
        "English": "Level-3 Red Emergency: Extreme catastrophic danger, immediate shelter-in-place and mandatory evacuation orders.",
        "Hindi": "स्तर-3 रेड इमरजेंसी (Extreme): अत्यधिक विनाशकारी खतरा, तत्काल सुरक्षित आश्रय और अनिवार्य निकासी आदेश।",
        "Telugu": "స్థాయి-3 రెడ్ ఎమర్జెన్సీ (Extreme): అత్యంత ప్రమాదకర పరిస్థితి, తక్షణ సురక్షిత ఆశ్రయం మరియు తరలింపు ఆదేశాలు.",
        "Spanish": "Alerta Roja Nivel 3 (Extreme): Peligro catastrófico extremo, refugio inmediato y evacuación obligatoria.",
        "French": "Vigilance Rouge Niveau 3 (Extreme) : Danger catastrophique extrême, confinement et évacuation immédiate.",
        "Tamil": "நிலை-3 சிவப்பு அவசரநிலை (Extreme): மிகக் கடுமையான ஆபத்து, உடனடி பாதுகாப்பு மற்றும் வெளியேற்ற உத்தரவு.",
        "Arabic": "طوارئ حمراء مستوى 3 (Extreme): خطر كارثي أقصى، احتموا فوراً ونفذوا أوامر الإخلاء الإلزامي."
    }
}


def sample_telemetry(event_type, severity):
    sev_scale = {"Moderate": 0.0, "Severe": 1.0, "Extreme": 2.0}[severity]
    if event_type == "Cyclone":
        temp = round(np.random.normal(27.0 - 0.5 * sev_scale, 1.2), 1)
        hum = round(np.clip(np.random.normal(86 + 4 * sev_scale, 3), 70, 100), 1)
        wind = round(np.clip(np.random.normal(95 + 38 * sev_scale, 8), 65, 240), 1)
        rain = round(np.clip(np.random.normal(110 + 65 * sev_scale, 15), 50, 380), 1)
        pres = round(np.clip(np.random.normal(985 - 22 * sev_scale, 4), 910, 1002), 1)
    elif event_type == "Flood":
        temp = round(np.random.normal(24.0, 1.8), 1)
        hum = round(np.clip(np.random.normal(90 + 3 * sev_scale, 2.5), 78, 100), 1)
        wind = round(np.clip(np.random.normal(32 + 10 * sev_scale, 5), 15, 75), 1)
        rain = round(np.clip(np.random.normal(145 + 95 * sev_scale, 18), 90, 480), 1)
        pres = round(np.clip(np.random.normal(1002 - 4 * sev_scale, 3), 988, 1012), 1)
    elif event_type == "Heatwave":
        temp = round(np.clip(np.random.normal(41.5 + 3.8 * sev_scale, 0.9), 38.5, 53.0), 1)
        hum = round(np.clip(np.random.normal(22 - 5 * sev_scale, 3.5), 6, 40), 1)
        wind = round(np.clip(np.random.normal(18 + 6 * sev_scale, 4), 5, 45), 1)
        rain = round(np.clip(np.random.normal(0.4, 0.4), 0.0, 2.5), 1)
        pres = round(np.clip(np.random.normal(1013 + 2 * sev_scale, 2.5), 1006, 1024), 1)
    elif event_type == "Thunderstorm":
        temp = round(np.random.normal(28.5 - 1.0 * sev_scale, 2.0), 1)
        hum = round(np.clip(np.random.normal(76 + 5 * sev_scale, 4), 60, 96), 1)
        wind = round(np.clip(np.random.normal(58 + 22 * sev_scale, 6), 40, 130), 1)
        rain = round(np.clip(np.random.normal(48 + 28 * sev_scale, 8), 20, 145), 1)
        pres = round(np.clip(np.random.normal(1001 - 6 * sev_scale, 3), 982, 1010), 1)
    else:  # Cold Wave
        temp = round(np.clip(np.random.normal(2.5 - 5.2 * sev_scale, 1.3), -16.0, 7.0), 1)
        hum = round(np.clip(np.random.normal(68 + 6 * sev_scale, 5), 45, 95), 1)
        wind = round(np.clip(np.random.normal(26 + 14 * sev_scale, 5), 10, 80), 1)
        rain = round(np.clip(np.random.normal(3.0 + 3.0 * sev_scale, 2.0), 0.0, 18.0), 1)
        pres = round(np.clip(np.random.normal(1024 + 6 * sev_scale, 3), 1015, 1042), 1)
    return temp, hum, wind, rain, pres


def generate_dataset():
    rows = []
    idx = 1
    events = list(EVENT_TEMPLATES.keys())
    # Generate 1530 balanced rows (5 events x 3 severities x 102 each = 1530)
    # 1500 go to training dataset, 30 (2 per event-severity pair) go to held-out 30-row test CSV
    for event_type in events:
        for severity in SEVERITIES:
            for rep in range(102):
                lang = LANGUAGES[(idx + rep) % len(LANGUAGES)]
                region = REGIONS[(idx + rep * 2) % len(REGIONS)]
                base_phrase = random.choice(EVENT_TEMPLATES[event_type][lang])
                sev_phrase = SEVERITY_MODIFIERS[severity][lang]
                temp, hum, wind, rain, pres = sample_telemetry(event_type, severity)
                advisory_text = (
                    f"{base_phrase}. {sev_phrase} "
                    f"[{region} | {lang}] Temp={temp}C, Humidity={hum}%, "
                    f"Wind={wind}km/h, Rain={rain}mm, Pressure={pres}hPa."
                )
                rows.append({
                    "Advisory_ID": f"CLIM-{idx:04d}",
                    "Language": lang,
                    "Region": region,
                    "Advisory_Text": advisory_text,
                    "Temperature_C": temp,
                    "Humidity_Pct": hum,
                    "Wind_Speed_Kmh": wind,
                    "Rainfall_mm": rain,
                    "Pressure_hPa": pres,
                    "Weather Event Type": event_type,
                    "Severity": severity,
                    "_is_test30": (rep >= 100)  # exactly 2 * 5 * 3 = 30 rows
                })
                idx += 1

    full_df = pd.DataFrame(rows)
    test30_full = full_df[full_df["_is_test30"]].drop(columns=["_is_test30"]).sample(frac=1.0, random_state=42).reset_index(drop=True)
    train_df = full_df[~full_df["_is_test30"]].drop(columns=["_is_test30"]).sample(frac=1.0, random_state=42).reset_index(drop=True)

    train_path = os.path.join(DATASET_DIR, "cross_lingual_weather_advisories.csv")
    test30_path = os.path.join(DATASET_DIR, "test_weather_advisories_30.csv")
    gt_path = os.path.join(MODEL_DIR, "test_ground_truth_30.json")

    train_df.to_csv(train_path, index=False)

    # Drop target columns from 30-row test CSV
    test30_no_target = test30_full.drop(columns=["Weather Event Type", "Severity"])
    test30_no_target.to_csv(test30_path, index=False)

    # Save reference ground truth for automated verification
    gt_records = test30_full[["Advisory_ID", "Weather Event Type", "Severity"]].to_dict(orient="records")
    with open(gt_path, "w", encoding="utf-8") as f:
        json.dump(gt_records, f, indent=2, ensure_ascii=False)

    print(f"Created training dataset: {train_path} -> {train_df.shape}")
    print(f"Created 30-row test CSV (targets dropped): {test30_path} -> {test30_no_target.shape}")
    print(f"Test CSV columns: {list(test30_no_target.columns)}")
    print("Training Weather Event Type counts:\n", train_df["Weather Event Type"].value_counts())
    print("Training Severity counts:\n", train_df["Severity"].value_counts())


if __name__ == "__main__":
    create_background()
    generate_dataset()
    print("Background and datasets generated successfully.")
