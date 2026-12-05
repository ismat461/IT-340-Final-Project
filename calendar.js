// Temperorary and designed to work on java, no database which is gonna be needed in future milestones for us
// This  version displays the City's regular recurring schedule.
// Holiday changes and special announcements are not included.

//
const zoneSelect = document.getElementById("zoneSelect");
const calendarMonth = document.getElementById("calendarMonth");
const calendarGrid = document.getElementById("calendarGrid");
const calendarMessage = document.getElementById("calendarMessage");
const previousMonthButton = document.getElementById("previousMonth");
const nextMonthButton = document.getElementById("nextMonth");
const exportCalendarButton = document.getElementById("exportCalendar");

let displayedMonth = new Date();
displayedMonth.setDate(1);
let selectedZone = "";
let selectedDate = null;

// Returns the date number of the first, second, third, etc. weekday in a month.
function getNthWeekday(year, month, weekday, occurrence) {
    const firstWeekday = new Date(year, month, 1).getDay();
    const firstOccurrence = 1 + ((weekday - firstWeekday + 7) % 7);
    return firstOccurrence + ((occurrence - 1) * 7);
}

// Returns the regular collection event(s) for a date and selected zone.
function getPickupEvents(year, month, day, zone) {
    const date = new Date(year, month, day);
    const weekday = date.getDay(); // Sunday = 0, Monday = 1, ..., Saturday = 6
    const events = [];

    if (!zone) return events;

    // Household trash: Zone A = Monday/Thursday; Zone B = Tuesday/Friday.
    const trashDays = zone === "A" ? [1, 4] : [2, 5];
    if (trashDays.includes(weekday)) {
        events.push({ type: "trash", label: "Household trash" });
    }

    // Newark's regular monthly Wednesday schedules.
    if (weekday === 3) {
        if (zone === "A") {
            if (day === getNthWeekday(year, month, 3, 1)) {
                events.push({ type: "bulk", label: "Bulk pickup" });
            }
            if (day === getNthWeekday(year, month, 3, 3)) {
                events.push({ type: "yard", label: "Yard waste" });
            }
        } else if (zone === "B") {
            if (day === getNthWeekday(year, month, 3, 2)) {
                events.push({ type: "bulk", label: "Bulk pickup" });
            }
            if (day === getNthWeekday(year, month, 3, 4)) {
                events.push({ type: "yard", label: "Yard waste" });
            }
        }
    }

    return events;
}

function formatDate(date) {
    return new Intl.DateTimeFormat("en-US", {
        weekday: "long",
        month: "long",
        day: "numeric",
        year: "numeric"
    }).format(date);
}
//M3-This function formats the date in a readable format for the calendar
function formatIcsDate(date) {
    return `${date.getFullYear()}${String(date.getMonth() + 1).padStart(2, "0")}${String(date.getDate()).padStart(2, "0")}`;
}


function escapeIcsText(text) {
    return text
        .replace(/\\/g, "\\\\")
        .replace(/\n/g, "\\n")
        .replace(/,/g, "\\,")
        .replace(/;/g, "\\;");
}

//M3-This function exports each pickup in the selected zone and displayed month as an all-day iCalendar event.
function exportCalendar() {
    if (!selectedZone) return;

    const year = displayedMonth.getFullYear();
    const month = displayedMonth.getMonth();
    const daysInMonth = new Date(year, month + 1, 0).getDate();
    const timestamp = new Date().toISOString().replace(/[-:]/g, "").replace(/\.\d{3}/, "");
    const monthName = displayedMonth.toLocaleDateString("en-US", { month: "long", year: "numeric" });
    const lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Newark Trash Calendar//EN",
        "CALSCALE:GREGORIAN",
        `X-WR-CALNAME:${escapeIcsText(`Newark Zone ${selectedZone} Pickup Calendar - ${monthName}`)}`
    ];

    for (let day = 1; day <= daysInMonth; day++) {
        const events = getPickupEvents(year, month, day, selectedZone);
        const startDate = new Date(year, month, day);
        const endDate = new Date(year, month, day + 1);

        events.forEach(event => {
            lines.push(
                "BEGIN:VEVENT",
                `UID:${formatIcsDate(startDate)}-${event.type}-zone-${selectedZone}@newark-trash-calendar`,
                `DTSTAMP:${timestamp}`,
                `DTSTART;VALUE=DATE:${formatIcsDate(startDate)}`,
                `DTEND;VALUE=DATE:${formatIcsDate(endDate)}`,
                `SUMMARY:${escapeIcsText(`Zone ${selectedZone} - ${event.label}`)}`,
                `DESCRIPTION:${escapeIcsText("Regular collection schedule; holiday changes are not included.")}`,
                "END:VEVENT"
            );
        });
    }

    lines.push("END:VCALENDAR");
    const calendarFile = new Blob([lines.join("\r\n") + "\r\n"], { type: "text/calendar;charset=utf-8" });
    const downloadUrl = URL.createObjectURL(calendarFile);
    const downloadLink = document.createElement("a");
    downloadLink.href = downloadUrl;
    downloadLink.download = `zone-${selectedZone.toLowerCase()}-pickups-${year}-${String(month + 1).padStart(2, "0")}.ics`;
    document.body.appendChild(downloadLink);
    downloadLink.click();
    downloadLink.remove();
    window.setTimeout(() => URL.revokeObjectURL(downloadUrl), 0);
}

function showDateDetails(date) {
    const events = getPickupEvents(
        date.getFullYear(),
        date.getMonth(),
        date.getDate(),
        selectedZone
    );

    if (!selectedZone) {
        calendarMessage.textContent = "Select Zone A or Zone B to see collection information.";
        return;
    }

    if (events.length > 0) {
        calendarMessage.textContent = `${formatDate(date)} — Zone ${selectedZone}: ${events.map(event => event.label).join(", ")}.`;
    } else {
        calendarMessage.textContent = `${formatDate(date)} — No regular collection is listed for Zone ${selectedZone}.`;
    }
}

// Builds the date buttons for the currently displayed month.
function renderCalendar() {
    const year = displayedMonth.getFullYear();
    const month = displayedMonth.getMonth();
    const firstWeekday = new Date(year, month, 1).getDay();
    const daysInMonth = new Date(year, month + 1, 0).getDate();
    const today = new Date();

    calendarMonth.textContent = displayedMonth.toLocaleDateString("en-US", {
        month: "long",
        year: "numeric"
    });

    // Keep the seven weekday headings and remove the old date cells.
    calendarGrid.querySelectorAll(".calendar-day, .calendar-empty").forEach(cell => cell.remove());

    // Add blank cells before day 1 so the dates line up with the correct weekday.
    for (let i = 0; i < firstWeekday; i++) {
        const blankCell = document.createElement("div");
        blankCell.className = "calendar-empty";
        blankCell.setAttribute("aria-hidden", "true");
        calendarGrid.appendChild(blankCell);
    }

    for (let day = 1; day <= daysInMonth; day++) {
        const date = new Date(year, month, day);
        const events = getPickupEvents(year, month, day, selectedZone);
        const dayButton = document.createElement("button");
        dayButton.type = "button";
        dayButton.className = "calendar-day";
        dayButton.setAttribute("aria-label", formatDate(date));

        if (date.toDateString() === today.toDateString()) {
            dayButton.classList.add("today");
        }
        if (selectedDate && date.toDateString() === selectedDate.toDateString()) {
            dayButton.classList.add("selected");
        }

        const number = document.createElement("span");
        number.className = "calendar-date-number";
        number.textContent = day;
        dayButton.appendChild(number);

        events.forEach(event => {
            dayButton.classList.add(`${event.type}-day`);
            const eventLabel = document.createElement("span");
            eventLabel.className = "calendar-event-label";
            eventLabel.textContent = event.label;
            dayButton.appendChild(eventLabel);
        });

        dayButton.addEventListener("click", () => {
            selectedDate = date;
            renderCalendar();
            showDateDetails(date);
        });

        calendarGrid.appendChild(dayButton);
    }

    if (!selectedZone) {
        calendarMessage.textContent = "Select Zone A or Zone B to show its regular pickup days.";
    } else if (selectedDate) {
        showDateDetails(selectedDate);
    } else {
        calendarMessage.textContent = `Showing the regular collection schedule for Zone ${selectedZone}. Select a date for details.`;
    }
}

zoneSelect.addEventListener("change", () => {
    selectedZone = zoneSelect.value;
    exportCalendarButton.disabled = !selectedZone;
    selectedDate = null;
    renderCalendar();
});

exportCalendarButton.addEventListener("click", exportCalendar);

previousMonthButton.addEventListener("click", () => {
    displayedMonth.setMonth(displayedMonth.getMonth() - 1);
    selectedDate = null;
    renderCalendar();
});

nextMonthButton.addEventListener("click", () => {
    displayedMonth.setMonth(displayedMonth.getMonth() + 1);
    selectedDate = null;
    renderCalendar();
});



renderCalendar();