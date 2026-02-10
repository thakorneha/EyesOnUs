const calendarEl = document.getElementById("calendar");
const streakInfo = document.getElementById("streakInfo");
const monthLabel = document.getElementById("monthLabel");
const prevBtn = document.getElementById("prevMonth");
const nextBtn = document.getElementById("nextMonth");

let streakDaysGlobal = [];
let currentDate = new Date(); // 🔥 controls month/year

function buildCalendar(year, month, streakDays) {
  const firstDay = new Date(year, month, 1).getDay();
  const daysInMonth = new Date(year, month + 1, 0).getDate();

  calendarEl.innerHTML = "";

  // Month title
  monthLabel.textContent = new Date(year, month).toLocaleString("default", {
    month: "long",
    year: "numeric"
  });

  // Empty leading cells
  for (let i = 0; i < firstDay; i++) {
    calendarEl.appendChild(document.createElement("div"));
  }

  for (let day = 1; day <= daysInMonth; day++) {
    const dateStr = `${year}-${String(month + 1).padStart(2, "0")}-${String(day).padStart(2, "0")}`;

    const cell = document.createElement("div");
    cell.className = "calendar-day";
    cell.textContent = day;

    if (streakDays.includes(dateStr)) {
      cell.classList.add("streak-day");
      cell.innerHTML = `${day}<span>🔥</span>`;
    }

    calendarEl.appendChild(cell);
  }
}

// 🔥 Load streak data ONCE
fetch("/api/streak")
  .then(res => res.json())
  .then(data => {
    streakDaysGlobal = Array.isArray(data.streak_days)
      ? data.streak_days
      : [];

    streakInfo.textContent = `🔥 Current Streak: ${data.current || 0} days`;

    buildCalendar(
      currentDate.getFullYear(),
      currentDate.getMonth(),
      streakDaysGlobal
    );
  })
  .catch(err => {
    console.error("❌ Streak fetch failed", err);
    streakInfo.textContent = "⚠️ Failed to load streak";
  });

// ⬅️ Previous month
prevBtn.addEventListener("click", () => {
  currentDate.setMonth(currentDate.getMonth() - 1);
  buildCalendar(
    currentDate.getFullYear(),
    currentDate.getMonth(),
    streakDaysGlobal
  );
});

// ➡️ Next month
nextBtn.addEventListener("click", () => {
  currentDate.setMonth(currentDate.getMonth() + 1);
  buildCalendar(
    currentDate.getFullYear(),
    currentDate.getMonth(),
    streakDaysGlobal
  );
});
