(function () {
  const mount = document.getElementById("instagram-feed");
  if (!mount) return;

  fetch("/data/instagram.json")
    .then((r) => r.json())
    .then((data) => {
      mount.innerHTML = `
        <div class="ig-card">
          <a class="ig-handle" href="${data.profileUrl}" target="_blank" rel="noopener noreferrer">${data.handle}</a>
          <iframe
            class="ig-embed"
            src="${data.embedUrl}"
            title="Malibu Road on Instagram"
            loading="lazy"
            allowtransparency="true"
            allowfullscreen
            scrolling="no"
            frameborder="0"
          ></iframe>
          <a class="ig-follow" href="${data.profileUrl}" target="_blank" rel="noopener noreferrer">Follow on Instagram</a>
        </div>`;
      const iframe = mount.querySelector(".ig-embed");
      if (iframe && data.embedHeight) iframe.style.height = `${data.embedHeight}px`;
    })
    .catch(() => {
      mount.innerHTML =
        '<a class="ig-follow" href="https://www.instagram.com/maliburoadmovie/" target="_blank" rel="noopener">@maliburoadmovie</a>';
    });
})();