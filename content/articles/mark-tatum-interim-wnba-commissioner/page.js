(function () {
  var root = "/images/articles/mark-tatum-interim-wnba-commissioner/faces/";
  var faces = {
    "Val Ackerman": root + "ackerman-face.jpg",
    "Donna Orender": root + "orender-face.jpg",
    "Laurel J. Richie": root + "richie-face.jpg",
    "Lisa Borders": root + "borders-face.jpg",
    "Cathy Engelbert": root + "engelbert-face.jpg",
    "Mark Tatum": root + "tatum-face.jpg"
  };
  var names = Object.keys(faces);
  document.querySelectorAll("#handoffs tbody td").forEach(function (cell) {
    var label = cell.getAttribute("data-label") || "";
    if (label !== "Outgoing" && label !== "Interim") return;
    var text = (cell.textContent || "").replace(/\s+/g, " ").trim();
    var name = names.filter(function (item) { return text.indexOf(item) === 0; })[0];
    if (!name || cell.querySelector("img")) return;
    var img = document.createElement("img");
    img.className = "roster-face";
    img.src = faces[name];
    img.alt = "";
    img.width = 36;
    img.height = 36;
    img.decoding = "async";
    img.loading = "lazy";
    cell.insertBefore(img, cell.firstChild);
  });
})();
