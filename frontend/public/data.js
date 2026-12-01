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
      date: "2026-10-15",
      messages: [
        { author: "Site Supervisor", timestamp: "2026-10-15 09:30 AM", text: "Framing and rough-in electrical inspection passed today. Drywall delivery scheduled for tomorrow." }
      ],
      photos: [
        { name: "timeline_overview.png", rel: "assets/demo_overview.png", phase: "Framing", room: "Main Rec Room", caption: "Sample basement framing and rough-in electrical progress." }
      ]
    },
    {
      date: "2026-10-20",
      messages: [
        { author: "Project Manager", timestamp: "2026-10-20 02:15 PM", text: "Drywall hanging is complete; taping and mudding starts Monday." }
      ],
      photos: []
    }
  ]
};
