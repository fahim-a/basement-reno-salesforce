window.TIMELINE_DATA = {
  total_days: 2,
  total_messages: 2,
  total_photos: 4,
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
        { name: "demo_1.jpeg", rel: "demo_photos/demo_1.jpeg", phase: "Drywall", room: "Main Rec Room", caption: "Drywall skim coat and sanding progress." },
        { name: "demo_2.jpeg", rel: "demo_photos/demo_2.jpeg", phase: "Drywall", room: "Hallway", caption: "Drywall finishing ahead of priming." }
      ]
    },
    {
      date: "2026-11-30",
      messages: [
        { author: "Site Supervisor", timestamp: "2026-11-30 10:08 AM", body: "Site Visit - November 30, 2026\n\nPrime = In Progress;\nWaterproofing & Tiling = Today;\nFurr out Shower Wall & Finish w/ Drywall Prime = This Week" }
      ],
      photos: [
        { name: "demo_3.jpeg", rel: "demo_photos/demo_3.jpeg", phase: "Paint", room: "Main Rec Room", caption: "Primer coat applied on walls." },
        { name: "demo_4.jpeg", rel: "demo_photos/demo_4.jpeg", phase: "Tiling", room: "Bathroom", caption: "Bathroom waterproofing and tiling prep." }
      ]
    }
  ]
};
