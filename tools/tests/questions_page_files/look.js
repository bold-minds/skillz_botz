// What a tab shows: the store's document, what the browser keeps, and, as displayed on the page, each card's choice and
// notes, the count, and the line about saving.
() => {
  const kept = Object.entries(localStorage).filter(([key]) => key.startsWith("answers/"));
  const card = (each) => [...each.querySelectorAll("[aria-pressed=true]")].map((button) => button.textContent)
    .concat(each.querySelector(".notes").value).join(" ");
  return {
    store: Object.values(JSON.parse(localStorage.getItem("db") ?? "{}"))[0] ?? null,
    browser: Object.fromEntries(kept.map(([key, value]) => [key.split("/")[2], JSON.parse(value)])),
    cards: [...document.querySelectorAll(".card")].map(card),
    count: document.getElementById("count").textContent,
    saved: document.getElementById("saved").textContent,
  };
}
