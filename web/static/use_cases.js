// To add a use case, append one entry here. The menu and the content panel are built from this list.
// Fields: id (unique, used in the URL hash), icon, name/dept/summary/steps (en + ar), docs, fee, days.
// Fee, documents and timeline below are placeholders copied from the seeded services table.
const USE_CASES = [
  {
    id: "id-renewal", icon: "🪪", docs: ["Expiring ID", "Passport photo"], fee: 40, days: 10,
    en: { name: "National ID renewal", dept: "Civil Affairs",
          summary: "Placeholder: renew an expiring or expired national ID. Most other services need a valid ID, so renew this first.",
          steps: ["Check your ID expiry date", "Prepare a recent passport photo", "Submit the renewal", "Collect your new ID"] },
    ar: { name: "تجديد الهوية الوطنية", dept: "الشؤون المدنية",
          summary: "نص تجريبي: جدّد هويتك الوطنية المنتهية أو التي توشك على الانتهاء. معظم الخدمات الأخرى تحتاج هوية سارية، لذا جدّدها أولاً.",
          steps: ["تحقق من تاريخ انتهاء هويتك", "جهّز صورة شخصية حديثة", "قدّم طلب التجديد", "استلم هويتك الجديدة"] }
  },
  {
    id: "address-change", icon: "🏠", docs: ["National ID", "Lease contract"], fee: 20, days: 3,
    en: { name: "Address change", dept: "Civil Affairs",
          summary: "Placeholder: update your registered address. Do this before renewing a license or registration tied to the address.",
          steps: ["Have a valid national ID", "Prepare a lease contract dated within 3 months", "Submit the change", "Confirm the new address on record"] },
    ar: { name: "تغيير العنوان", dept: "الشؤون المدنية",
          summary: "نص تجريبي: حدّث عنوانك المسجل. أنجز ذلك قبل تجديد أي رخصة أو تسجيل مرتبط بالعنوان.",
          steps: ["تأكد من أن هويتك سارية", "جهّز عقد إيجار حديث خلال 3 أشهر", "قدّم طلب التغيير", "تأكد من تسجيل العنوان الجديد"] }
  },
  {
    id: "license-renewal", icon: "🏪", docs: ["National ID", "Existing license", "Tax clearance certificate"], fee: 150, days: 7,
    en: { name: "Business license renewal", dept: "Commerce",
          summary: "Placeholder: renew your business license within 30 days of expiry. A late fee applies after expiry.",
          steps: ["Complete an address change if you moved", "Get a current tax clearance certificate", "Submit the renewal", "Receive your renewed license"] },
    ar: { name: "تجديد الرخصة التجارية", dept: "التجارة",
          summary: "نص تجريبي: جدّد رخصتك التجارية خلال 30 يوماً من انتهائها. تُطبق غرامة تأخير بعد الانتهاء.",
          steps: ["أنجز تغيير العنوان إذا انتقلت", "احصل على شهادة إبراء ذمة ضريبية سارية", "قدّم طلب التجديد", "استلم رخصتك المجددة"] }
  },
  {
    id: "vehicle-transfer", icon: "🚗", docs: ["National ID", "Vehicle title", "Insurance certificate"], fee: 90, days: 5,
    en: { name: "Vehicle registration transfer", dept: "Transport",
          summary: "Placeholder: transfer a vehicle registration. A current address must be on file and the insurance must be valid.",
          steps: ["Complete an address change if you moved", "Confirm your insurance is valid", "Submit the transfer", "Receive the updated registration"] },
    ar: { name: "نقل تسجيل المركبة", dept: "النقل",
          summary: "نص تجريبي: انقل تسجيل مركبة. يجب أن يكون العنوان الحالي مسجلاً وأن يكون التأمين ساريًا.",
          steps: ["أنجز تغيير العنوان إذا انتقلت", "تأكد من سريان التأمين", "قدّم طلب النقل", "استلم التسجيل المحدّث"] }
  }
];
