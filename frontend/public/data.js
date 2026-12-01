window.TIMELINE_DATA = {
  total_days: 2,
  total_messages: 2,
  total_photos: 1,
  has_summary: true,
  summary_rows: [
    { label: "Contract Total", value: "$45,000.00" },
    { label: "Paid to Date", value: "$22,500.00" },
    { label: "Remaining Balance", value: "$22,500.00" }
  ],
  payment_rows: [
    { date: "2026-10-01", description: "Deposit (50%)", amount: "$22,500.00", status: "Paid" }
  ],
  change_order_rows: [],
  days: [
    {
      date: "2026-11-27",
      messages: [
        { author: "Site Supervisor", timestamp: "2026-11-27 11:14 AM", body: "Site Visit - November 27, 2026\n\nDrywall Skim Coat = In Progress;\nPrime = Monday;\nPrime Check = Tuesday" }
      ],
      photos: [
        { name: "timeline_overview.png", rel: "assets/demo_overview.png", phase: "Drywall", room: "Main Rec Room", caption: "Drywall skim coat in progress ahead of priming." }
      ]
    },
    {
      date: "2026-11-30",
      messages: [
        { author: "Site Supervisor", timestamp: "2026-11-30 10:08 AM", body: "Site Visit - November 30, 2026\n\nPrime = In Progress;\nWaterproofing & Tiling = Today;\nFurr out Shower Wall & Finish w/ Drywall Prime = This Week" }
      ],
      photos: []
    }
  ]
};
