export type AppLang = "en" | "te";

export interface TranslationSet {
  brandName: string;
  brandTagline: string;
  disclaimer: string;
  nav: {
    home: string;
    marketPrice: string;
    forecast: string;
    bestMandi: string;
    advisory: string;
    cropStorage: string;
    weather: string;
    reports: string;
  };
  common: {
    selectedCrop: string;
    yourMandi: string;
    state: string;
    district: string;
    loading: string;
    refresh: string;
    tryAgain: string;
    perQuintal: string;
    quintals: string;
    estimatedNote: string;
    noGuaranteedPrice: string;
    lastUpdated: string;
    required: string;
    optional: string;
    allDistricts: string;
    actualData: string;
    predictedData: string;
    viewAll: string;
    saveChanges: string;
    cancel: string;
  };
  confidence: {
    HIGH: string;
    MEDIUM: string;
    LOW: string;
    UNAVAILABLE: string;
    helper: string;
  };
  sources: {
    VERIFIED_SOURCE_DATA: string;
    DOWNLOADED_SOURCE_DATA: string;
    USER_UPLOADED_DATA: string;
    SIMULATED_DEMO_DATA: string;
    UNKNOWN: string;
  };
  home: {
    title: string;
    subtitle: string;
    q1Title: string;
    q1Explain: string;
    q2Title: string;
    q2Explain: string;
    q3Title: string;
    q3Explain: string;
    q4Title: string;
    q4Explain: string;
    q5Title: string;
    q5Explain: string;
    ctaAdvisory: string;
    ctaCompare: string;
    ctaForecast: string;
    mandiCompareTitle: string;
    mandiCompareSubtitle: string;
    trendTitle: string;
    trendSubtitle: string;
    whyTitle: string;
    weatherTitle: string;
  };
  forecast: {
    title: string;
    subtitle: string;
    farmerTab: string;
    technicalTab: string;
    horizonQuestion: string;
    expectedPrice: string;
    lowerRange: string;
    upperRange: string;
    howReliable: string;
    simpleGuideTitle: string;
    chartTitle: string;
    chartSubtitle: string;
  };
  bestMandi: {
    title: string;
    subtitle: string;
    quantityLabel: string;
    buyerOfferLabel: string;
    sortLabel: string;
    bestOptionTag: string;
    whyRecommendedTitle: string;
    tableNote: string;
  };
  advisory: {
    title: string;
    subtitle: string;
    formTitle: string;
    formSubtitle: string;
    cropLabel: string;
    mandiLabel: string;
    quantityLabel: string;
    quantityPlaceholder: string;
    offerLabel: string;
    offerHelp: string;
    urgencyLabel: string;
    deadlineLabel: string;
    storageToggle: string;
    storageTypeLabel: string;
    storageCostLabel: string;
    partialToggle: string;
    submitBtn: string;
    submittingBtn: string;
    whatToDo: string;
    expectedBenefit: string;
    expensesAndLoss: string;
    whyTitle: string;
    risksTitle: string;
    smsTitle: string;
    copyBtn: string;
    copiedBtn: string;
  };
}

export const TRANSLATIONS: Record<AppLang, TranslationSet> = {
  en: {
    brandName: "Mandi Mitra",
    brandTagline: "Farmer Selling & Price Guide",
    disclaimer:
      "Estimates use available mandi records and local cost inputs. Future prices are uncertain and never guaranteed — confirm local buyer & transport rates before dispatch.",
    nav: {
      home: "Home",
      marketPrice: "Today's Market Price",
      forecast: "Price Forecast",
      bestMandi: "Find Best Mandi",
      advisory: "Sell or Wait Advice",
      cropStorage: "Crop & Storage",
      weather: "Weather & Arrivals",
      reports: "Reports",
    },
    common: {
      selectedCrop: "Select Crop",
      yourMandi: "Your Nearby Mandi",
      state: "State",
      district: "District",
      loading: "Loading latest mandi information...",
      refresh: "Refresh Data",
      tryAgain: "Try Again",
      perQuintal: "/quintal",
      quintals: "quintals",
      estimatedNote: "Estimated",
      noGuaranteedPrice: "Forecast ranges show possible outcomes — never guaranteed market prices.",
      lastUpdated: "Latest price date",
      required: "Required",
      optional: "Optional",
      allDistricts: "All Districts",
      actualData: "Actual Mandi Prices",
      predictedData: "Expected Future Price",
      viewAll: "View Details",
      saveChanges: "Save Changes",
      cancel: "Cancel",
    },
    confidence: {
      HIGH: "High Reliability",
      MEDIUM: "Moderate Reliability",
      LOW: "Low Reliability",
      UNAVAILABLE: "Not Enough Data",
      helper: "Shows how accurately forecasts tracked past price changes and how fresh the data is.",
    },
    sources: {
      VERIFIED_SOURCE_DATA: "Official API Data",
      DOWNLOADED_SOURCE_DATA: "Imported Market Dataset",
      USER_UPLOADED_DATA: "Your Uploaded File",
      SIMULATED_DEMO_DATA: "Demo Fallback Data",
      UNKNOWN: "Unknown Source",
    },
    home: {
      title: "Should I sell today, wait, or go to another mandi?",
      subtitle:
        "Clear net-return guidance after transport, mandi fees, and crop storage spoilage — built for quick everyday decisions.",
      q1Title: "1. What is today's market price?",
      q1Explain: "Latest typical selling price (modal price) reported at your mandi.",
      q2Title: "2. What could prices be in 2 weeks?",
      q2Explain: "Estimated 14-day middle forecast (never guaranteed).",
      q3Title: "3. Which mandi gives the highest net return?",
      q3Explain: "Highest money left in hand after transport and selling costs.",
      q4Title: "4. Should I sell now or wait?",
      q4Explain: "Clear recommendation based on crop shelf-life, price outlook & urgency.",
      q5Title: "5. How reliable is this advice?",
      q5Explain: "Based on historical forecast accuracy and market data freshness.",
      ctaAdvisory: "Check My Crop Decision",
      ctaCompare: "Compare All Mandis",
      ctaForecast: "View 14–28 Day Forecast",
      mandiCompareTitle: "Estimated Cash in Hand Across Nearby Mandis (Today)",
      mandiCompareSubtitle: "Green bar = Estimated money left after transport & fees. Grey bar = Raw mandi price.",
      trendTitle: "Recent 30-Day Market Price Trend",
      trendSubtitle: "Daily actual prices at your selected mandi (₹ per quintal)",
      whyTitle: "Why this recommendation makes sense",
      weatherTitle: "Local Weather & Crop Arrivals",
    },
    forecast: {
      title: "Future Price Outlook (2 to 4 Weeks Ahead)",
      subtitle:
        "Check expected price direction over the next 14, 21, and 28 days, along with the lower and upper price range.",
      farmerTab: "Simple Farmer View",
      technicalTab: "Technical Accuracy & Models",
      horizonQuestion: "How many days ahead do you want to check the price?",
      expectedPrice: "Expected Price",
      lowerRange: "Lower Range (May drop to)",
      upperRange: "Upper Range (May reach)",
      howReliable: "Forecast Reliability",
      simpleGuideTitle: "How to read this page in simple words",
      chartTitle: "Past Actual Prices vs Expected Future Prices (₹/quintal)",
      chartSubtitle:
        "Green solid line = actual past prices · Amber dashed line = expected future price · Shaded area = likely upper/lower range.",
    },
    bestMandi: {
      title: "Find the Best Mandi for Your Profit",
      subtitle:
        "The highest mandi rate is not always the best. Compare your actual money left after truck hire, loading, mandi fees, and transit spoilage.",
      quantityLabel: "How much crop do you have? (Quintals)",
      buyerOfferLabel: "Local trader offer today (₹/quintal, optional)",
      sortLabel: "Sort markets by",
      bestOptionTag: "Best Net Return",
      whyRecommendedTitle: "Why we ranked these mandis this way",
      tableNote: "Transport and distance figures are estimates unless you enter your own transporter quote in Reports.",
    },
    advisory: {
      title: "Sell Now or Wait Advisory",
      subtitle:
        "Enter your crop quantity, cash need, and storage option to compare selling today, transporting elsewhere, storing safely, or splitting your lot.",
      formTitle: "Tell Us About Your Crop",
      formSubtitle: "Fill the required fields marked * and press Get Selling Advice.",
      cropLabel: "Which crop are you selling?",
      mandiLabel: "Which mandi is nearest to you?",
      quantityLabel: "How much crop do you have? (Quintals)",
      quantityPlaceholder: "e.g., 25",
      offerLabel: "Any local buyer offer today? (₹/quintal)",
      offerHelp: "Optional — leave empty to use today's mandi rate.",
      urgencyLabel: "How soon do you need cash?",
      deadlineLabel: "Latest day you can sell (Days)",
      storageToggle: "Do you have safe storage for this crop?",
      storageTypeLabel: "What type of storage do you have?",
      storageCostLabel: "Your storage cost (₹/quintal per day)",
      partialToggle: "Also check splitting 50% sell now + 50% store",
      submitBtn: "Get Sell or Wait Advice",
      submittingBtn: "Checking best option...",
      whatToDo: "Recommended Action",
      expectedBenefit: "Estimated Money Left After Expenses",
      expensesAndLoss: "Storage, Transport & Possible Losses",
      whyTitle: "Main Reasons for This Advice",
      risksTitle: "Important Risks & Assumptions to Check",
      smsTitle: "Simple SMS Summary to Share or Save",
      copyBtn: "Copy Message",
      copiedBtn: "Copied!",
    },
  },
  te: {
    brandName: "మండి మిత్ర",
    brandTagline: "రైతు పంట అమ్మకపు మార్గదర్శి",
    disclaimer:
      "ఈ వివరాలు అందుబాటులో ఉన్న మార్కెట్ ధరలు మరియు రవాణా ఖర్చుల అంచనాలపై ఆధారపడి ఉంటాయి. ఇవి హామీ ధరలు కావు — అమ్మకానికి ముందు స్థానిక ధరలు మరియు రవాణా ఖర్చులను నిర్ధారించుకోండి.",
    nav: {
      home: "హోమ్ (ముఖ్య పేజీ)",
      marketPrice: "నేటి మార్కెట్ ధర",
      forecast: "ధర అంచనా",
      bestMandi: "ఉత్తమ మండి కనుగొనండి",
      advisory: "ఇప్పుడే అమ్మాలా / ఆగాలా?",
      cropStorage: "పంట & నిల్వ వివరాలు",
      weather: "వాతావరణం & రాకలు",
      reports: "డేటా & రిపోర్టులు",
    },
    common: {
      selectedCrop: "పంటను ఎంచుకోండి",
      yourMandi: "మీ సమీప మండి",
      state: "రాష్ట్రం",
      district: "జిల్లా",
      loading: "తాజా మండి వివరాలు లోడ్ అవుతున్నాయి...",
      refresh: "సమాచారం రిఫ్రెష్ చేయండి",
      tryAgain: "మళ్ళీ ప్రయత్నించండి",
      perQuintal: "/క్వింటాల్",
      quintals: "క్వింటాళ్లు",
      estimatedNote: "అంచనా",
      noGuaranteedPrice: "భవిష్యత్ ధర అంచనాలు సాధ్యమైన పరిధిని మాత్రమే చూపుతాయి — ఇవి ఖచ్చితమైన హామీ ధరలు కావు.",
      lastUpdated: "తాజా ధర తేదీ",
      required: "తప్పనిసరి",
      optional: "ఐచ్ఛికం",
      allDistricts: "అన్ని జిల్లాలు",
      actualData: "అసలు మండి ధరలు",
      predictedData: "అంచనా భవిష్యత్ ధర",
      viewAll: "వివరాలు చూడండి",
      saveChanges: "మార్పులు సేవ్ చేయండి",
      cancel: "రద్దు చేయండి",
    },
    confidence: {
      HIGH: "అధిక నమ్మకం",
      MEDIUM: "మధ్యస్థ నమ్మకం",
      LOW: "తక్కువ నమ్మకం",
      UNAVAILABLE: "సరిపడా డేటా లేదు",
      helper: "గత ధరలను అంచనా ఎంత ఖచ్చితంగా పట్టుకుందో మరియు డేటా తాజాగా ఉందో సూచిస్తుంది.",
    },
    sources: {
      VERIFIED_SOURCE_DATA: "అధికారిక API డేటా",
      DOWNLOADED_SOURCE_DATA: "మార్కెట్ డేటాసెట్",
      USER_UPLOADED_DATA: "మీరు అప్‌లోడ్ చేసిన ఫైల్",
      SIMULATED_DEMO_DATA: "డెమో నమూనా డేటా",
      UNKNOWN: "తెలియని మూలం",
    },
    home: {
      title: "ఇప్పుడే అమ్మాలా, ఆగాలా, లేక వేరే మండికి తీసుకెళ్లాలా?",
      subtitle:
        "రవాణా ఖర్చులు, మండి రుసుములు మరియు నిల్వ నష్టం తీసివేసిన తర్వాత రైతుకు చేతికి వచ్చే అసలు ఆదాయాన్ని పోల్చి చూడండి.",
      q1Title: "1. నేటి మార్కెట్ ధర ఎంత?",
      q1Explain: "మీ మండిలో నమోదైన తాజా సాధారణ (మోడల్) ధర.",
      q2Title: "2. రాబోయే 2 వారాలలో ధర ఎలా ఉండవచ్చు?",
      q2Explain: "14 రోజుల మధ్యస్థ అంచనా ధర (హామీ ధర కాదు).",
      q3Title: "3. ఏ మండిలో నికర ఆదాయం ఎక్కువగా వస్తుంది?",
      q3Explain: "రవాణా & ఇతర ఖర్చులు పోను చేతికి వచ్చే ఎక్కువ మొత్తం.",
      q4Title: "4. ఇప్పుడే అమ్మాలా లేదా వేచి ఉండాలా?",
      q4Explain: "పంట నిల్వ సామర్థ్యం, ధర అంచనా & మీ నగదు అవసరం ఆధారంగా సలహా.",
      q5Title: "5. ఈ సలహా ఎంత నమ్మదగినది?",
      q5Explain: "గత అంచనాల ఖచ్చితత్వం మరియు డేటా తాజాదనం ఆధారంగా.",
      ctaAdvisory: "నా పంటకు సలహా పొందండి",
      ctaCompare: "అన్ని మండీలను పోల్చండి",
      ctaForecast: "14–28 రోజుల అంచనా చూడండి",
      mandiCompareTitle: "సమీప మండీలలో చేతికి వచ్చే నికర ఆదాయం (ఈరోజు)",
      mandiCompareSubtitle: "ఆకుపచ్చ గీత = ఖర్చులు పోను నికర ఆదాయం · బూడిద గీత = మండి ప్రకటించిన ధర.",
      trendTitle: "గత 30 రోజుల మండి ధరల మార్పు",
      trendSubtitle: "మీరు ఎంచుకున్న మండిలో రోజువారీ ధరలు (₹/క్వింటాల్)",
      whyTitle: "ఈ సలహా ఎందుకు ఇవ్వబడింది?",
      weatherTitle: "స్థానిక వాతావరణం & పంట రాకలు",
    },
    forecast: {
      title: "రాబోయే 2 నుండి 4 వారాల ధర అంచనా",
      subtitle: "రాబోయే 14, 21, 28 రోజులలో ధర పెరుగుతుందో లేదో, తక్కువ మరియు ఎక్కువ పరిధులతో చూడండి.",
      farmerTab: "సాధారణ రైతు వీక్షణ",
      technicalTab: "సాంకేతిక మోడల్ వివరాలు",
      horizonQuestion: "ఎన్ని రోజుల ముందుకు ధర చూడాలనుకుంటున్నారు?",
      expectedPrice: "అంచనా ధర",
      lowerRange: "కనిష్ట పరిధి (ఇంత వరకు తగ్గొచ్చు)",
      upperRange: "గరిష్ట పరిధి (ఇంత వరకు పెరగొచ్చు)",
      howReliable: "అంచనా నమ్మకం",
      simpleGuideTitle: "ఈ పేజీని సులభంగా అర్థం చేసుకోవడం ఎలా?",
      chartTitle: "గత అసలు ధరలు మరియు భవిష్యత్ అంచనా పరిధి (₹/క్వింటాల్)",
      chartSubtitle: "ఆకుపచ్చ లైన్ = పాత అసలు ధరలు · పసుపు గీత = అంచనా ధర · రంగు బ్యాండ్ = సాధ్యమైన ధర పరిధి.",
    },
    bestMandi: {
      title: "ఎక్కువ నికర లాభం ఇచ్చే ఉత్తమ మండి",
      subtitle:
        "ఎక్కువ ధర ఉన్న మండి ఎప్పుడూ లాభదాయకం కాదు. రవాణా, లోడింగ్, మండి ఫీజులు పోను చేతికి వచ్చే నికర మొత్తాన్ని పోల్చండి.",
      quantityLabel: "మీ దగ్గర ఉన్న పంట పరిమాణం (క్వింటాళ్లు)",
      buyerOfferLabel: "స్థానిక వ్యాపారి నేటి ఆఫర్ (₹/క్వింటాల్, ఐచ్ఛికం)",
      sortLabel: "వరుస క్రమం మార్చండి",
      bestOptionTag: "ఉత్తమ నికర ఆదాయం",
      whyRecommendedTitle: "మండీల ర్యాంకింగ్ ఇలా ఎందుకు ఉంది?",
      tableNote: "మీ స్వంత ట్రాన్స్‌పోర్ట్ ధరను రిపోర్టుల పేజీలో మార్చకపోతే అంచనా రవాణా ఖర్చులు ఉపయోగించబడతాయి.",
    },
    advisory: {
      title: "ఇప్పుడే అమ్మాలా లేక ఆగాలా? — రైతు సలహా",
      subtitle: "మీ పంట బరువు, నగదు అవసరం, నిల్వ సౌకర్యం నమోదు చేసి సరైన నిర్ణయం తీసుకోండి.",
      formTitle: "మీ పంట వివరాలను నమోదు చేయండి",
      formSubtitle: "* గుర్తు ఉన్న వివరాలు నింపి బటన్ నొక్కండి.",
      cropLabel: "మీరు ఏ పంట అమ్ముతున్నారు?",
      mandiLabel: "మీకు దగ్గరలోని మండి ఏది?",
      quantityLabel: "మీ దగ్గర ఎంత పంట ఉంది? (క్వింటాళ్లు)",
      quantityPlaceholder: "ఉదా: 25",
      offerLabel: "నేడు స్థానిక వ్యాపారి చెప్పిన ధర (₹/క్వింటాల్)",
      offerHelp: "ఐచ్ఛికం — ఖాళీగా వదిలితే నేటి మండి ధర వాడబడుతుంది.",
      urgencyLabel: "మీకు డబ్బు ఎంత త్వరగా అవసరం?",
      deadlineLabel: "మీరు అమ్మగల చివరి రోజు (రోజులు)",
      storageToggle: "పంటను సురక్షితంగా నిల్వ చేసే సౌకర్యం ఉందా?",
      storageTypeLabel: "ఏ రకమైన నిల్వ సౌకర్యం ఉంది?",
      storageCostLabel: "నిల్వ ఖర్చు (₹/క్వింటాల్ రోజుకు)",
      partialToggle: "సగం ఇప్పుడే అమ్మి + సగం నిల్వ చేయడం కూడా పోల్చండి",
      submitBtn: "అమ్మకపు సలహా చూడండి",
      submittingBtn: "లెక్కిస్తోంది...",
      whatToDo: "రైతుకు ముఖ్య సూచన",
      expectedBenefit: "ఖర్చులు పోను చేతికి వచ్చే అంచనా ఆదాయం",
      expensesAndLoss: "నిల్వ, రవాణా ఖర్చులు మరియు సంభావ్య నష్టాలు",
      whyTitle: "ఈ సూచనకు ప్రధాన కారణాలు",
      risksTitle: "గమనించాల్సిన ముఖ్యమైన రిస్క్‌లు & షరతులు",
      smsTitle: "ఫోన్‌లో సేవ్ చేసుకోవడానికి / పంపడానికి SMS సారాంశం",
      copyBtn: "సందేశాన్ని కాపీ చేయండి",
      copiedBtn: "కాపీ అయింది!",
    },
  },
};

const ACTION_LABELS_TE: Record<string, string> = {
  "SELL NOW": "ఇప్పుడే అమ్మండి (SELL NOW)",
  WAIT: "వేచి ఉండండి / నిల్వ చేయండి (WAIT)",
  "SELL AT ANOTHER MANDI": "మరొక మండిలో అమ్మండి (SELL AT ANOTHER MANDI)",
  "PARTIAL SELL": "సగం ఇప్పుడే అమ్మి, సగం నిల్వ చేయండి (PARTIAL SELL)",
  "CHECK MOISTURE": "తేమ శాతం పరీక్షించండి (CHECK MOISTURE)",
  "DRY FIRST": "ముందుగా పంటను ఎండబెట్టండి (DRY FIRST)",
  "INSUFFICIENT DATA": "సరిపడా డేటా లేదు (INSUFFICIENT DATA)",
};

export function formatActionHeading(action: string | undefined, lang: AppLang): string {
  if (!action) return "—";
  if (lang === "te" && ACTION_LABELS_TE[action]) return ACTION_LABELS_TE[action];
  return action;
}
