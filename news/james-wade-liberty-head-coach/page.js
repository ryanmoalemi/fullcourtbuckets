(function () {
  function face(td, src) {
    if (!td || td.querySelector("img")) return;
    var img = document.createElement("img");
    img.className = "roster-face";
    img.src = src;
    img.alt = "";
    img.width = 32;
    img.height = 32;
    img.loading = "lazy";
    img.decoding = "async";
    td.insertBefore(img, td.firstChild);
  }
  document.querySelectorAll("#liberty-coaches tbody tr").forEach(function (tr) {
    var td = tr.cells && tr.cells[0];
    if (!td) return;
    var name = td.textContent.replace(/\s+/g, " ").trim();
    if (name === "James Wade") {
      face(td, "/images/articles/james-wade-liberty-head-coach/wade-face.webp");
    }
    if (name === "Chris DeMarco") {
      face(td, "/images/articles/wnba-head-coaches-2027/hero-1200.webp");
    }
  });
})();
