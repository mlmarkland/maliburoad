(function () {
  if (document.getElementById("malibu-recombo-sidecar")) return;
  var el = document.createElement("aside");
  el.id = "malibu-recombo-sidecar";
  el.className = "malibu-recombo-sidecar";
  el.setAttribute("aria-label", "Malibu Road recombination tagline");
  el.innerHTML =
    "<strong>Malibu Road</strong>Recombination of linear Movies with Grok";
  document.body.appendChild(el);
})();