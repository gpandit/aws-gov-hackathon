// Amounts and rules are placeholders taken from the product brief. Each text is { en, ar }.
const FINE_GROUPS = [
  { title: { en: "Traffic, Parking & Tolls", ar: "المرور والمواقف والرسوم" },
    note: { en: "Federal traffic law and local police/RTA rules. Dubai Police adds a AED 10 knowledge fee and a AED 10 innovation fee per violation.",
            ar: "بموجب قانون المرور الاتحادي وأنظمة الشرطة وهيئة الطرق والمواصلات. تضيف شرطة دبي رسم معرفة 10 دراهم ورسم ابتكار 10 دراهم عن كل مخالفة." },
    fines: [
      { id: "speeding", n: { en: "Speeding", ar: "تجاوز السرعة" }, a: { en: "AED 300 – 3,000", ar: "300 – 3,000 درهم" },
        d: { en: "Depends on how far over the limit. Black points and possible impoundment for high speeds.", ar: "حسب مقدار التجاوز. نقاط سوداء وقد تُحجز المركبة عند السرعات العالية." } },
      { id: "red-light", n: { en: "Jumping a red light", ar: "تجاوز الإشارة الحمراء" }, a: { en: "AED 1,000+", ar: "1,000 درهم فأكثر" },
        d: { en: "12 black points and 30-day impoundment. Higher for heavy vehicles.", ar: "12 نقطة سوداء وحجز المركبة 30 يوماً. أعلى للمركبات الثقيلة." } },
      { id: "mobile-phone", n: { en: "Using a mobile phone while driving", ar: "استخدام الهاتف أثناء القيادة" }, a: { en: "AED 800", ar: "800 درهم" },
        d: { en: "4 black points.", ar: "4 نقاط سوداء." } },
      { id: "seatbelt", n: { en: "Seatbelt / child seat violation", ar: "عدم ربط حزام الأمان / مقعد الطفل" }, a: { en: "AED 400", ar: "400 درهم" },
        d: { en: "4 black points.", ar: "4 نقاط سوداء." } },
      { id: "tailgating", n: { en: "Tailgating / unsafe following distance", ar: "عدم ترك مسافة أمان" }, a: { en: "AED 400", ar: "400 درهم" },
        d: { en: "4 black points.", ar: "4 نقاط سوداء." } },
      { id: "parking-unpaid", n: { en: "Parking: not paid or renewed (Dubai)", ar: "المواقف: عدم الدفع أو التجديد (دبي)" }, a: { en: "AED 100 – 150", ar: "100 – 150 درهم" }, d: { en: "", ar: "" } },
      { id: "parking-illegal", n: { en: "Parking: illegal parking", ar: "المواقف: وقوف مخالف" }, a: { en: "AED 500", ar: "500 درهم" }, d: { en: "", ar: "" } },
      { id: "parking-reserved", n: { en: "Parking: spot reserved for people of determination", ar: "المواقف: موقف مخصص لأصحاب الهمم" }, a: { en: "AED 1,000", ar: "1,000 درهم" },
        d: { en: "6 black points.", ar: "6 نقاط سوداء." } },
      { id: "reckless", n: { en: "Reckless driving", ar: "القيادة المتهورة" }, a: { en: "AED 2,000+", ar: "2,000 درهم فأكثر" },
        d: { en: "Court-set penalties, license suspension and impoundment possible.", ar: "قد تُفرض عقوبات قضائية وتعليق الرخصة وحجز المركبة." } },
      { id: "dui", n: { en: "Dangerous driving / DUI (severe)", ar: "القيادة الخطرة / تحت تأثير المسكر (جسيمة)" }, a: { en: "AED 20,000 – 200,000+", ar: "20,000 – 200,000 درهم فأكثر" },
        d: { en: "Court-set penalties, jail time, license suspension and long impoundment.", ar: "عقوبات قضائية وسجن وتعليق الرخصة وحجز طويل للمركبة." } },
      { id: "salik", n: { en: "Salik toll: insufficient balance", ar: "سالك: رصيد غير كافٍ" }, a: { en: "AED 50 / day", ar: "50 درهماً يومياً" },
        d: { en: "When you pass a toll gate without enough balance and do not top up within the grace period.", ar: "عند عبور بوابة الرسوم برصيد غير كافٍ وعدم الشحن خلال مهلة السماح." } }
    ] },
  { title: { en: "Public Transport (Metro, Tram & Buses)", ar: "النقل العام (المترو والترام والحافلات)" },
    note: { en: "Enforced by RTA and public transport inspectors.", ar: "يطبقها مفتشو هيئة الطرق والمواصلات والنقل العام." },
    fines: [
      { id: "pt-food", n: { en: "Eating or drinking (incl. water, gum) or sitting in a restricted cabin", ar: "الأكل أو الشرب (بما فيه الماء والعلكة) أو الجلوس في مقصورة مخصصة" }, a: { en: "AED 100", ar: "100 درهم" },
        d: { en: "Gold Class or Women & Children cabin.", ar: "مقصورة الدرجة الذهبية أو النساء والأطفال." } },
      { id: "pt-ticket", n: { en: "No valid ticket / Nol card, or smoking / vaping", ar: "عدم وجود تذكرة / بطاقة نول سارية، أو التدخين" }, a: { en: "AED 200", ar: "200 درهم" }, d: { en: "", ar: "" } },
      { id: "pt-sleep", n: { en: "Sleeping in prohibited areas", ar: "النوم في الأماكن الممنوعة" }, a: { en: "AED 300", ar: "300 درهم" }, d: { en: "", ar: "" } },
      { id: "pt-damage", n: { en: "Damaging property or misusing emergency equipment", ar: "إتلاف الممتلكات أو إساءة استخدام معدات الطوارئ" }, a: { en: "AED 2,000", ar: "2,000 درهم" }, d: { en: "", ar: "" } }
    ] },
  { title: { en: "Public Hygiene, Littering & Municipality Rules", ar: "النظافة العامة والمخلفات وأنظمة البلدية" },
    note: { en: "Issued by municipalities for littering, noise and public nuisance.", ar: "تصدرها البلديات عن رمي المخلفات والضوضاء والإزعاج العام." },
    fines: [
      { id: "hy-litter", n: { en: "Spitting or littering in public", ar: "البصق أو رمي المخلفات في الأماكن العامة" }, a: { en: "AED 500", ar: "500 درهم" }, d: { en: "", ar: "" } },
      { id: "hy-vehicle", n: { en: "Littering from a moving vehicle", ar: "رمي المخلفات من مركبة متحركة" }, a: { en: "AED 1,000", ar: "1,000 درهم" },
        d: { en: "6 black points.", ar: "6 نقاط سوداء." } },
      { id: "hy-broad", n: { en: "Broader hygiene and municipal breaches", ar: "مخالفات النظافة والبلدية الأخرى" }, a: { en: "AED 100 – 100,000", ar: "100 – 100,000 درهم" },
        d: { en: "Up to AED 100,000 for serious violations such as dumping waste or marine pollution.", ar: "حتى 100,000 درهم للمخالفات الجسيمة مثل إلقاء النفايات أو تلويث البحر." } },
      { id: "hy-noise", n: { en: "Excessive noise, unauthorized amplifiers, dirty or abandoned vehicles", ar: "الضوضاء المفرطة ومكبرات الصوت غير المرخصة والمركبات المتسخة أو المهجورة" }, a: { en: "AED 500 – 1,000", ar: "500 – 1,000 درهم" },
        d: { en: "Rises for repeat offenses.", ar: "تزداد عند التكرار." } }
    ] },
  { title: { en: "Visa, Residency & Immigration", ar: "التأشيرات والإقامة والهجرة" },
    note: { en: "Issued by ICP / GDRFA. Lapsed health insurance can block visa renewals and trigger penalties.", ar: "تصدرها الهيئة الاتحادية للهوية والجنسية / الإقامة وشؤون الأجانب. قد يمنع انتهاء التأمين الصحي تجديد التأشيرة ويستوجب غرامات." },
    fines: [
      { id: "visa", n: { en: "Visa overstay, late renewal, or unlawful housing / employment", ar: "تجاوز مدة التأشيرة أو التأخر في التجديد أو الإيواء / التوظيف غير القانوني" }, a: { en: "Varies", ar: "تختلف" },
        d: { en: "Scales from daily or monthly fines up to AED 10,000 – 100,000+, and prison or deportation in severe cases.", ar: "من غرامات يومية أو شهرية إلى 10,000 – 100,000 درهم فأكثر، والسجن أو الإبعاد في الحالات الجسيمة." } }
    ] },
  { title: { en: "Labor & Business Regulations", ar: "أنظمة العمل والأعمال" },
    note: { en: "Issued by MOHRE and licensing bodies.", ar: "تصدرها وزارة الموارد البشرية والتوطين وجهات الترخيص." },
    fines: [
      { id: "labor", n: { en: "Unpaid wages, unlicensed work, missing permits, consumer or regulatory breaches", ar: "عدم دفع الأجور أو العمل دون ترخيص أو غياب التصاريح أو مخالفات المستهلك والأنظمة" }, a: { en: "Varies", ar: "تختلف" },
        d: { en: "", ar: "" } }
    ] }
];

// To add a use case, append one entry here. The menu and the content panel are built from this list.
// Fields: id (unique, used in the URL hash), icon, name/dept/summary/steps (en + ar), docs, fee, days.
// Fee, documents and timeline below are placeholders copied from the seeded services table.
const USE_CASES = [
  {
    id: "id-renewal", icon: "🪪", start: "/service/id-renewal", docs: ["Expiring ID", "Passport photo"], fee: 40, days: 10,
    short: { en: "National ID", ar: "الهوية الوطنية" },
    en: { name: "National ID renewal", dept: "Civil Affairs",
          summary: "Placeholder: renew an expiring or expired national ID. Most other services need a valid ID, so renew this first.",
          steps: ["Check your ID expiry date", "Prepare a recent passport photo", "Submit the renewal", "Collect your new ID"] },
    ar: { name: "تجديد الهوية الوطنية", dept: "الشؤون المدنية",
          summary: "نص تجريبي: جدّد هويتك الوطنية المنتهية أو التي توشك على الانتهاء. معظم الخدمات الأخرى تحتاج هوية سارية، لذا جدّدها أولاً.",
          steps: ["تحقق من تاريخ انتهاء هويتك", "جهّز صورة شخصية حديثة", "قدّم طلب التجديد", "استلم هويتك الجديدة"] }
  },
  {
    id: "address-change", icon: "🏠", docs: ["National ID", "Lease contract"], fee: 20, days: 3,
    short: { en: "Address Change", ar: "تغيير العنوان" },
    en: { name: "Address change", dept: "Civil Affairs",
          summary: "Placeholder: update your registered address. Do this before renewing a license or registration tied to the address.",
          steps: ["Have a valid national ID", "Prepare a lease contract dated within 3 months", "Submit the change", "Confirm the new address on record"] },
    ar: { name: "تغيير العنوان", dept: "الشؤون المدنية",
          summary: "نص تجريبي: حدّث عنوانك المسجل. أنجز ذلك قبل تجديد أي رخصة أو تسجيل مرتبط بالعنوان.",
          steps: ["تأكد من أن هويتك سارية", "جهّز عقد إيجار حديث خلال 3 أشهر", "قدّم طلب التغيير", "تأكد من تسجيل العنوان الجديد"] }
  },
  {
    id: "license-renewal", icon: "🏪", docs: ["National ID", "Existing license", "Tax clearance certificate"], fee: 150, days: 7,
    short: { en: "Business License", ar: "الرخصة التجارية" },
    en: { name: "Business license renewal", dept: "Commerce",
          summary: "Placeholder: renew your business license within 30 days of expiry. A late fee applies after expiry.",
          steps: ["Complete an address change if you moved", "Get a current tax clearance certificate", "Submit the renewal", "Receive your renewed license"] },
    ar: { name: "تجديد الرخصة التجارية", dept: "التجارة",
          summary: "نص تجريبي: جدّد رخصتك التجارية خلال 30 يوماً من انتهائها. تُطبق غرامة تأخير بعد الانتهاء.",
          steps: ["أنجز تغيير العنوان إذا انتقلت", "احصل على شهادة إبراء ذمة ضريبية سارية", "قدّم طلب التجديد", "استلم رخصتك المجددة"] }
  },
  {
    id: "vehicle-transfer", icon: "🚗", docs: ["National ID", "Vehicle title", "Insurance certificate"], fee: 90, days: 5,
    short: { en: "Vehicle Transfer", ar: "نقل المركبة" },
    en: { name: "Vehicle registration transfer", dept: "Transport",
          summary: "Placeholder: transfer a vehicle registration. A current address must be on file and the insurance must be valid.",
          steps: ["Complete an address change if you moved", "Confirm your insurance is valid", "Submit the transfer", "Receive the updated registration"] },
    ar: { name: "نقل تسجيل المركبة", dept: "النقل",
          summary: "نص تجريبي: انقل تسجيل مركبة. يجب أن يكون العنوان الحالي مسجلاً وأن يكون التأمين ساريًا.",
          steps: ["أنجز تغيير العنوان إذا انتقلت", "تأكد من سريان التأمين", "قدّم طلب النقل", "استلم التسجيل المحدّث"] }
  },
  {
    // No fee, documents or timeline yet: they are not in the services table. The panel hides empty facts.
    id: "visitor-visa", icon: "🛂", short: { en: "Visitor Visa", ar: "تأشيرة زيارة" },
    en: { name: "Visitor Visa Request", dept: "Immigration",
          summary: "Placeholder: request an entry visa for a visitor you are hosting.",
          steps: ["Enter the visitor's details", "Upload the required documents", "Review and submit the request", "Track the decision"] },
    ar: { name: "طلب تأشيرة زيارة", dept: "الهجرة",
          summary: "نص تجريبي: اطلب تأشيرة دخول لزائر تستضيفه.",
          steps: ["أدخل بيانات الزائر", "ارفع المستندات المطلوبة", "راجع الطلب وقدّمه", "تابع القرار"] }
  },
  {
    id: "fines-payment", icon: "💳", short: { en: "Pay Fines", ar: "دفع المخالفات" },
    en: { name: "Fines Payment", dept: "Traffic and Police",
          summary: "Placeholder: look up your outstanding fines and pay them online.",
          steps: ["Identify yourself", "Review your outstanding fines", "Choose the fines to pay", "Pay and receive a receipt"] },
    ar: { name: "دفع المخالفات", dept: "المرور والشرطة",
          summary: "نص تجريبي: اطّلع على مخالفاتك المستحقة وادفعها عبر الإنترنت.",
          steps: ["عرّف بنفسك", "راجع مخالفاتك المستحقة", "اختر المخالفات المراد دفعها", "ادفع واستلم الإيصال"] },
    // Fine categories shown in the panel. Each fine: n = name, a = amount ("Varies" ones will be handled from user input later), d = detail.
    fineGroups: FINE_GROUPS
  }
];
