(() => {
  const state = {
    user: window.MOVIE_MAGIC.user, status: "", city: "", search: "", genre: "", language: "",
    paymentMethod: localStorage.getItem("movieMagicPaymentMethod") || "upi",
  };
  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
  const money = (paise) => `₹${(paise / 100).toLocaleString("en-IN", { maximumFractionDigits: 0 })}`;
  const esc = (value) => String(value ?? "").replace(/[&<>"']/g, (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[char]));
  let toastTimer;
  function toast(message) {
    const node = $("#toast"); node.textContent = message; node.classList.add("show");
    clearTimeout(toastTimer); toastTimer = setTimeout(() => node.classList.remove("show"), 3200);
  }
  async function api(url, options = {}) {
    const token = $('meta[name="csrf-token"]').content;
    const headers = { "Content-Type": "application/json", "X-CSRFToken": token, ...(options.headers || {}) };
    const response = await fetch(url, { credentials: "same-origin", ...options, headers });
    const type = response.headers.get("content-type") || "";
    const result = type.includes("application/json") ? await response.json() : {};
    if (!response.ok) {
      if (response.status === 400 && /session token expired/i.test(result.error || "")) {
        window.location.reload();
        return new Promise(() => {});
      }
      throw new Error(result.error || `Request failed (${response.status})`);
    }
    return result;
  }
  function modal(content, small = false) {
    $("#modalRoot").innerHTML = `<div class="modal-backdrop"><section class="modal${small ? " modal-small" : ""}" role="dialog" aria-modal="true">${content}<button class="modal-close" aria-label="Close dialog">×</button></section></div>`;
    $(".modal-close").addEventListener("click", closeModal);
    $(".modal-backdrop").addEventListener("click", (event) => { if (event.target.classList.contains("modal-backdrop")) closeModal(); });
    document.addEventListener("keydown", escapeModal, { once: true });
  }
  function escapeModal(event) { if (event.key === "Escape") closeModal(); }
  function closeModal() { $("#modalRoot").innerHTML = ""; }
  function showForm(title, subtitle, fields, submitText, onSubmit, extra = "") {
    modal(`<p class="eyebrow">WELCOME TO MOVIE MAGIC</p><h2>${title}</h2><p class="modal-subtitle">${subtitle}</p><form class="form-stack" id="dialogForm">${fields}<button class="button button-primary" type="submit">${submitText}</button>${extra}</form>`, true);
    $("#dialogForm").addEventListener("submit", async (event) => {
      event.preventDefault();
      const button = $("button[type=submit]", event.currentTarget); button.disabled = true;
      try { await onSubmit(new FormData(event.currentTarget)); }
      catch (error) { toast(error.message); button.disabled = false; }
    });
  }
  function loginForm() {
    showForm("Good to see you.", "Sign in to find your next big-screen moment.", `<label>Email address<input name="email" type="email" required autocomplete="email"></label><label>Password<input name="password" type="password" required autocomplete="current-password"></label>`, "Sign in", async (form) => {
      const result = await api("/api/login", { method: "POST", body: JSON.stringify(Object.fromEntries(form)) });
      state.user = result.user; closeModal(); updateAccount(); toast(`Welcome back, ${result.user.name.split(" ")[0]}.`);
    }, `<button type="button" class="link-button" id="switchRegister">New here? Create an account</button><button type="button" class="link-button" id="forgotPassword">Forgot your password?</button>`);
    $("#switchRegister").addEventListener("click", registerForm);
    $("#forgotPassword").addEventListener("click", resetForm);
  }
  function registerForm() {
    showForm("Join the good seats.", "Create your Movie Magic account.", `<label>Your name<input name="name" required minlength="2" autocomplete="name"></label><label>Email address<input name="email" type="email" required autocomplete="email"></label><label>Password<input name="password" type="password" required minlength="10" autocomplete="new-password"></label>`, "Create account", async (form) => {
      const result = await api("/api/register", { method: "POST", body: JSON.stringify(Object.fromEntries(form)) });
      state.user = result.user; closeModal(); updateAccount(); toast("Your account is ready. Enjoy the show!");
    }, `<button type="button" class="link-button" id="switchLogin">Already have an account? Sign in</button>`);
    $("#switchLogin").addEventListener("click", loginForm);
  }
  function resetForm() {
    showForm("Reset your password.", "Enter your account email. If a reset service is configured, instructions will be sent.", `<label>Email address<input name="email" type="email" required></label>`, "Send instructions", async (form) => {
      const result = await api("/api/password-reset", { method: "POST", body: JSON.stringify(Object.fromEntries(form)) });
      closeModal();
      if (result.development_token) {
        const token = result.development_token;
        showForm("Choose a new password.", "Development reset token is ready; paste it into this form.", `<label>Reset token<input name="token" required value="${esc(token)}"></label><label>New password<input name="password" type="password" minlength="10" required></label>`, "Update password", async (values) => {
          await api("/api/password-reset/complete", { method: "POST", body: JSON.stringify(Object.fromEntries(values)) });
          closeModal(); toast("Password updated. Sign in with your new password.");
        }, "", true);
      } else toast(result.message);
    });
  }
  function avatarMarkup(user, extraClass = "") {
    return user.avatar_url
      ? `<img class="account-avatar ${extraClass}" src="${esc(user.avatar_url)}" alt="${esc(user.name)} profile photo">`
      : `<span class="account-avatar account-avatar-fallback ${extraClass}" aria-hidden="true">${esc(user.name.slice(0, 1).toUpperCase())}</span>`;
  }
  async function updateAccount() {
    const button = $("#accountButton");
    if (!state.user) { button.textContent = "Sign in"; button.onclick = loginForm; return; }
    button.innerHTML = `${avatarMarkup(state.user, "account-avatar-small")}<span>${esc(state.user.name.split(" ")[0])}</span>`;
    button.onclick = () => state.user.role === "admin" ? adminDashboard() : openAccountDrawer();
  }
  async function openAccountDrawer(activePage = "account") {
    try {
      const { user } = await api("/api/profile");
      state.user = user;
      $("#modalRoot").innerHTML = `<div class="account-drawer-backdrop"><aside class="account-drawer" role="dialog" aria-modal="true" aria-label="My account"><header class="account-drawer-header"><div class="account-identity">${avatarMarkup(user)}<div><strong>${esc(user.name)}</strong><small>${esc(user.email)}</small></div></div><button class="modal-close" aria-label="Close account menu">×</button></header><nav class="account-nav" aria-label="Account navigation">${[
        ["account", "◉", "My account"], ["bookings", "▣", "Bookings"], ["profile", "✎", "Edit profile"],
        ["payments", "₹", "Bill & payments"], ["vouchers", "◇", "Gift vouchers"],
        ["payment-settings", "▤", "Payment settings"], ["settings", "⚙", "Account settings"],
        ["about", "✦", "About us"], ["theatres", "⌖", "Nearby theatres"], ["logout", "↪", "Logout"],
      ].map(([key, icon, label]) => `<button class="account-nav-item${key === activePage ? " active" : ""}" data-account-page="${key}"><span>${icon}</span>${label}</button>`).join("")}</nav><section id="accountContent" class="account-content"></section></aside></div>`;
      $(".account-drawer-backdrop").addEventListener("click", (event) => {
        if (event.target.classList.contains("account-drawer-backdrop")) closeModal();
      });
      $(".modal-close").addEventListener("click", closeModal);
      $$(".account-nav-item").forEach((item) => item.addEventListener("click", () => {
        if (item.dataset.accountPage === "logout") return signOut();
        $$(".account-nav-item").forEach((nav) => nav.classList.toggle("active", nav === item));
        renderAccountPage(item.dataset.accountPage);
      }));
      await renderAccountPage(activePage);
    } catch (error) { toast(error.message); }
  }
  async function renderAccountPage(page) {
    const content = $("#accountContent");
    if (!content) return;
    if (page === "account") {
      content.innerHTML = `<p class="eyebrow">YOUR MOVIE MAGIC</p><h2>Welcome, ${esc(state.user.name.split(" ")[0])}.</h2><p class="modal-subtitle">Your account, movie nights, and preferences in one place.</p><div class="account-quicklinks"><button class="button button-primary" data-account-shortcut="bookings">View bookings</button><button class="button button-outline" data-account-shortcut="profile">Edit profile</button></div><div class="account-highlight"><span>MEMBER SINCE</span><strong>Movie Magic member</strong><small>Discover your next favourite movie and make it a night to remember.</small></div>`;
      $$("[data-account-shortcut]").forEach((button) => button.onclick = () => openAccountDrawer(button.dataset.accountShortcut));
      return;
    }
    if (page === "profile") {
      content.innerHTML = `<p class="eyebrow">YOUR DETAILS</p><h2>Edit profile</h2><form id="accountProfileForm" class="account-profile-form"><label class="photo-picker">${avatarMarkup(state.user)}<span>Change profile photo<input id="profilePhoto" type="file" accept="image/*"></span></label><label>Name<input name="name" required minlength="2" maxlength="80" value="${esc(state.user.name)}"></label><label>Email<input value="${esc(state.user.email)}" disabled></label><label>Phone<input name="phone" maxlength="24" value="${esc(state.user.phone || "")}"></label><button class="button button-primary" type="submit">Save changes</button></form>`;
      let avatar = state.user.avatar_url || "";
      $("#profilePhoto").addEventListener("change", async (event) => {
        const file = event.target.files[0];
        if (!file) return;
        if (!file.type.startsWith("image/") || file.size > 5 * 1024 * 1024) {
          toast("Choose an image under 5 MB.");
          event.target.value = "";
          return;
        }
        try {
          const image = new Image();
          const objectUrl = URL.createObjectURL(file);
          image.src = objectUrl;
          await image.decode();
          const scale = Math.min(1, 320 / Math.max(image.naturalWidth, image.naturalHeight));
          const canvas = document.createElement("canvas");
          canvas.width = Math.max(1, Math.round(image.naturalWidth * scale));
          canvas.height = Math.max(1, Math.round(image.naturalHeight * scale));
          canvas.getContext("2d").drawImage(image, 0, 0, canvas.width, canvas.height);
          URL.revokeObjectURL(objectUrl);
          avatar = canvas.toDataURL("image/jpeg", 0.78);
          if (avatar.length > 170000) throw new Error("That image is too detailed. Try a smaller photo.");
          $(".photo-picker .account-avatar").outerHTML = avatarMarkup({ ...state.user, avatar_url: avatar });
        } catch (error) { toast(error.message || "Could not read that image."); }
      });
      $("#accountProfileForm").addEventListener("submit", async (event) => {
        event.preventDefault();
        const formData = new FormData(event.currentTarget);
        try {
          const result = await api("/api/profile", { method: "PATCH", body: JSON.stringify({
            name: formData.get("name"), phone: formData.get("phone"), avatar_url: avatar,
          }) });
          state.user = result.user;
          updateAccount();
          toast("Profile updated.");
          await renderAccountPage("profile");
        } catch (error) { toast(error.message); }
      });
      return;
    }
    if (page === "bookings") {
      const { bookings } = await api("/api/bookings");
      const rows = bookings.map((booking) => `<article class="account-list-card"><div><strong>${esc(booking.movie_title)}</strong><span>${esc(booking.theatre_name)} · ${esc(booking.city)}</span><span>${esc(booking.show_date)} · ${esc(booking.show_time)} · Seats ${esc(booking.seat_labels)}</span><small>${esc(booking.reference)} · ${esc(booking.status)} · ${esc(booking.payment_status)}</small></div>${booking.status === "confirmed" ? `<a class="button button-outline" href="/api/bookings/${booking.id}/ticket.pdf">Ticket PDF</a>` : ""}</article>`).join("");
      content.innerHTML = `<p class="eyebrow">YOUR MOVIE NIGHTS</p><h2>Bookings</h2><p class="modal-subtitle">Tickets and booking history.</p>${rows || `<p class="account-empty">No bookings yet. Pick a movie and book your seats.</p>`}`;
      return;
    }
    if (page === "payments") {
      const { payments } = await api("/api/payments");
      const rows = payments.map((payment) => `<article class="account-list-card"><div><strong>${esc(payment.movie_title)} · ${money(payment.amount)}</strong><span>${esc(payment.created_at)} · ${esc(payment.provider)}</span><small>${esc(payment.reference)} · ${esc(payment.status)}</small></div></article>`).join("");
      content.innerHTML = `<p class="eyebrow">PAYMENT HISTORY</p><h2>Bill & payments</h2><p class="modal-subtitle">Charges recorded for your Movie Magic bookings.</p>${rows || `<p class="account-empty">No payments have been recorded.</p>`}`;
      return;
    }
    if (page === "payment-settings") {
      const methods = [
        ["upi", "UPI", "Google Pay, PhonePe, Paytm, Navi UPI and more"],
        ["card", "Credit or debit card", "Visa, Mastercard, RuPay and more"],
        ["netbanking", "Net banking", "Pay directly through your bank"],
      ];
      content.innerHTML = `<p class="eyebrow">PAYMENT PREFERENCES</p><h2>Payment settings</h2><p class="modal-subtitle">Choose a preferred way to pay at checkout. You can change it for every booking. Payment details are entered only with the payment provider and are never saved here.</p><div class="payment-preferences">${methods.map(([key, title, detail]) => `<button class="payment-preference${state.paymentMethod === key ? " active" : ""}" type="button" data-preferred-method="${key}" aria-pressed="${state.paymentMethod === key}"><span class="payment-preference-icon">${key === "upi" ? "⌁" : key === "card" ? "▰" : "▤"}</span><span><strong>${title}</strong><small>${detail}</small></span><i aria-hidden="true">${state.paymentMethod === key ? "✓" : ""}</i></button>`).join("")}</div><p class="payment-settings-note">Your preference is stored in this browser only. No card numbers, CVVs, UPI PINs, or bank credentials are stored by Movie Magic.</p>`;
      $$("[data-preferred-method]", content).forEach((button) => button.addEventListener("click", () => {
        state.paymentMethod = button.dataset.preferredMethod;
        localStorage.setItem("movieMagicPaymentMethod", state.paymentMethod);
        $$("[data-preferred-method]", content).forEach((item) => {
          const active = item === button;
          item.classList.toggle("active", active);
          item.setAttribute("aria-pressed", String(active));
          $("i", item).textContent = active ? "✓" : "";
        });
        toast("Preferred payment method updated.");
      }));
      return;
    }
    const pages = {
      vouchers: ["GIFT A MOVIE NIGHT", "Gift vouchers", "Gift voucher purchases and redemption are not enabled for this local app yet. No voucher codes are being sold or accepted."],
      settings: ["ACCOUNT & SECURITY", "Account settings", "Your account uses a password-protected sign-in. Use the password reset flow to change a forgotten password. Keep your email secure; payment details are handled by the checkout provider and are not stored here."],
      about: ["THE MOVIE MAGIC STORY", "About us", "Movie Magic helps you discover films, find cinema showtimes, choose seats, and keep your digital tickets together. Have a question? Contact hello@moviemagic.example."],
    };
    if (page === "theatres") return loadNearbyTheatres();
    const [eyebrow, title, copy] = pages[page] || pages.about;
    content.innerHTML = `<p class="eyebrow">${eyebrow}</p><h2>${title}</h2><p class="modal-subtitle">${copy}</p>${page === "settings" ? `<button id="resetPasswordFromSettings" class="button button-outline">Start password reset</button>` : ""}`;
    if (page === "settings") $("#resetPasswordFromSettings").onclick = resetForm;
  }
  async function signOut() {
    try {
      await api("/api/logout", { method: "POST", body: "{}" });
      state.user = null;
      closeModal();
      updateAccount();
      toast("You are signed out.");
    } catch (error) { toast(error.message); }
  }
  async function loadNearbyTheatres() {
    const content = $("#accountContent");
    content.innerHTML = `<p class="eyebrow">FIND YOUR BIG SCREEN</p><h2>Nearby theatres</h2><p class="modal-subtitle">Use your location to choose the closest supported city, then browse theatre names and showtimes.</p><div class="theatre-location-bar"><button id="locateTheatres" class="button button-primary">⌖ Use my location</button><select id="theatreCity" aria-label="Choose theatre city"><option value="">All cities</option>${$("#citySelect").innerHTML.replace('<option value="">All cities</option>', "")}</select></div><p id="locationNote" class="form-note">Location is only used in your browser to select a nearby city.</p><div id="nearbyTheatreList" class="nearby-theatre-list">Loading theatres…</div>`;
    $("#theatreCity").value = state.city;
    $("#theatreCity").onchange = async (event) => {
      state.city = event.target.value;
      $("#citySelect").value = state.city;
      await renderTheatreResults();
    };
    $("#locateTheatres").onclick = locateTheatres;
    await renderTheatreResults();
  }
  async function openTheatreFinder() {
    if (state.user && state.user.role !== "admin") return openAccountDrawer("theatres");
    modal(`<section id="accountContent" class="theatre-guest-panel"></section>`);
    await loadNearbyTheatres();
  }
  async function renderTheatreResults() {
    const city = $("#theatreCity").value;
    const { theatres } = await api(`/api/theatres?city=${encodeURIComponent(city)}`);
    $("#nearbyTheatreList").innerHTML = theatres.map((theatre) => `<article class="nearby-theatre-card"><div class="nearby-theatre-heading"><div><strong>${esc(theatre.name)}</strong><span>${esc(theatre.city)} · ${esc(theatre.address)}</span><small>${esc(theatre.facilities)}</small></div><span class="theatre-icon">▣</span></div><div class="theatre-showtimes">${theatre.shows.length ? theatre.shows.map((show) => `<button class="theatre-showtime" data-show="${show.id}"><strong>${esc(show.movie)}</strong><span>${esc(show.date)} · ${esc(show.time)}</span><small>${money(show.price)} · ${show.available_seats} seats available</small></button>`).join("") : `<p>No upcoming showtimes listed.</p>`}</div></article>`).join("") || `<p class="account-empty">No theatres found for this location.</p>`;
    $$(".theatre-showtime").forEach((button) => button.onclick = () => {
      if (!state.user) {
        closeModal();
        loginForm();
        return;
      }
      const showId = Number(button.dataset.show);
      const movieTitle = button.querySelector("strong").textContent;
      api("/api/movies").then(({ movies }) => {
        const movie = movies.find((item) => item.title === movieTitle);
        closeModal();
        if (movie) selectSeats(showId, movie.id);
      }).catch((error) => toast(error.message));
    });
  }
  function locateTheatres() {
    if (!navigator.geolocation) { toast("Location is not available in this browser."); return; }
    $("#locationNote").textContent = "Requesting your location…";
    navigator.geolocation.getCurrentPosition(async ({ coords }) => {
      const cityCenters = [
        { name: "Bengaluru", lat: 12.9716, lon: 77.5946 },
        { name: "Chennai", lat: 13.0827, lon: 80.2707 },
        { name: "Mumbai", lat: 19.076, lon: 72.8777 },
      ];
      const nearest = cityCenters.reduce((best, city) => {
        const distance = Math.hypot((coords.latitude - city.lat) * 111, (coords.longitude - city.lon) * 105);
        return !best || distance < best.distance ? { ...city, distance } : best;
      }, null);
      state.city = nearest.name;
      $("#theatreCity").value = nearest.name;
      $("#citySelect").value = nearest.name;
      $("#locationNote").textContent = `Showing theatres in ${nearest.name}, selected from your location. Exact venue distances are not available.`;
      try { await renderTheatreResults(); } catch (error) { toast(error.message); }
    }, () => {
      $("#locationNote").textContent = "Location permission was denied or unavailable. Choose a city to browse theatres.";
      toast("Could not access your location. You can still choose a city.");
    }, { enableHighAccuracy: false, timeout: 10000, maximumAge: 300000 });
  }
  async function loadCities() {
    const result = await api("/api/cities");
    $("#citySelect").innerHTML += result.cities.map((city) => `<option>${esc(city)}</option>`).join("");
  }
  async function loadMovies() {
    const params = new URLSearchParams({ q: state.search, city: state.city, genre: state.genre, language: state.language, status: state.status });
    try {
      const { movies } = await api(`/api/movies?${params}`);
      $("#movieGrid").innerHTML = movies.map((movie, index) => `<article class="movie-card" style="animation-delay:${index * 45}ms" data-movie="${movie.id}"><div class="movie-poster"><img loading="lazy" src="${esc(movie.poster_url)}" alt="${esc(movie.title)} poster"><span class="movie-rating">${movie.rating ? `<span>★</span> ${esc(movie.rating)}` : "COMING SOON"}</span><span class="movie-badge">${movie.status === "upcoming" ? "COMING SOON" : "NOW SHOWING"}</span><a class="trailer-link" target="_blank" rel="noopener noreferrer" href="${esc(movie.trailer_url)}" onclick="event.stopPropagation()">▷ &nbsp; WATCH TRAILER</a></div><div class="movie-info"><h3 class="movie-title">${esc(movie.title)}</h3><div class="movie-meta"><span>${esc(movie.genre.split(",")[0])} · ${esc(movie.duration_minutes)} min</span><span>${esc(movie.language)}</span></div><button class="movie-book" data-movie="${movie.id}">${movie.status === "upcoming" ? "DISCOVER FILM" : "FIND SHOWTIMES"} &nbsp; ↗</button></div></article>`).join("");
      $("#emptyMovies").hidden = movies.length > 0;
      const genres = [...new Set(movies.flatMap((movie) => movie.genre.split(",").map((item) => item.trim())))].sort();
      const languages = [...new Set(movies.map((movie) => movie.language))].sort();
      const genreSelect = $("#genreSelect"), languageSelect = $("#languageSelect");
      const oldGenre = genreSelect.value, oldLanguage = languageSelect.value;
      genreSelect.innerHTML = `<option value="">All genres</option>${genres.map((value) => `<option>${esc(value)}</option>`).join("")}`;
      languageSelect.innerHTML = `<option value="">All languages</option>${languages.map((value) => `<option>${esc(value)}</option>`).join("")}`;
      genreSelect.value = oldGenre; languageSelect.value = oldLanguage;
    } catch (error) { toast(error.message); }
  }
  async function chooseShow(movieId) {
    if (!state.user) { loginForm(); return; }
    try {
      const params = new URLSearchParams({ city: state.city });
      const { shows } = await api(`/api/movies/${movieId}/shows?${params}`);
      const groups = new Map();
      shows.forEach((show) => { const key = `${show.theatre_name}|${show.city}|${show.address}|${show.facilities}`; if (!groups.has(key)) groups.set(key, []); groups.get(key).push(show); });
      const groupedHtml = [...groups.entries()].map(([key, list]) => {
        const [name, city, address, facilities] = key.split("|");
        const times = list.map((show) => `<button class="show-time" data-show="${show.id}" data-title="${esc(show.movie_title || "")}">${esc(show.show_date.slice(5))} · ${esc(show.show_time)}<br><small>${money(show.regular_price)} · ${show.available_seats} seats</small></button>`).join("");
        return `<div class="show-card"><div class="show-card-head"><span>${esc(name)}</span><span>${esc(city)}</span></div><p class="show-card-sub">${esc(address)} · ${esc(facilities)}</p><div class="show-times">${times}</div></div>`;
      }).join("");
      modal(`<p class="eyebrow">PICK YOUR SCREEN</p><h2>Choose a showtime.</h2><p class="modal-subtitle">Live availability · prices shown per seat</p><div class="show-list">${groupedHtml || `<p>No upcoming showtimes in this city. Try another city.</p>`}</div>`);
      $$(".show-time").forEach((button) => button.addEventListener("click", () => selectSeats(Number(button.dataset.show), movieId)));
    } catch (error) { toast(error.message); }
  }
  async function selectSeats(showId, movieId) {
    try {
      const { seats, prices: showPrices } = await api(`/api/shows/${showId}/seats`);
      const movie = await api("/api/movies");
      const movieInfo = movie.movies.find((item) => item.id === movieId);
      modal(`<p class="eyebrow">THE BEST SEAT IN THE HOUSE</p><h2>Make it yours.</h2><p class="modal-subtitle">${esc(movieInfo.title)} · Choose up to 8 seats</p><div class="seat-legend"><span><i class="legend-dot"></i> Available</span><span><i class="legend-dot" style="border-color:#b5975d"></i> Premium</span><span><i class="legend-dot" style="border-color:#9b6b82"></i> Recliner</span><span><i class="legend-dot" style="background:#424044"></i> Unavailable</span></div><div class="seat-screen"></div><div class="seat-map">${"ABCDEFGH".split("").map((row) => `<div class="seat-row"><span class="row-label">${row}</span>${seats.filter((seat) => seat.label[0] === row).map((seat) => `<button class="seat ${seat.category} ${seat.status !== "available" ? seat.status : ""}" aria-label="${seat.label} ${seat.category} ${seat.status}" data-seat="${seat.label}" data-category="${seat.category}" ${seat.status !== "available" ? "disabled" : ""}>${seat.label.slice(1)}</button>`).join("")}</div>`).join("")}</div><div class="seat-summary"><div><strong id="seatTotal">Select seats</strong><small id="seatDetail">Regular ${money(showPrices.regular_price)} · Premium ${money(showPrices.premium_price)} · Recliner ${money(showPrices.recliner_price)}</small></div><button id="continueSeats" class="button button-primary" disabled>Continue</button></div>`);
      const selected = new Set();
      const prices = { regular: Number(showPrices.regular_price), premium: Number(showPrices.premium_price), recliner: Number(showPrices.recliner_price) };
      $$(".seat:not(:disabled)").forEach((button) => button.addEventListener("click", () => {
        if (selected.has(button.dataset.seat)) { selected.delete(button.dataset.seat); button.classList.remove("selected"); }
        else if (selected.size < 8) { selected.add(button.dataset.seat); button.classList.add("selected"); }
        else toast("You can select up to 8 seats per booking.");
        const total = [...selected].reduce((sum, label) => sum + prices[$(`[data-seat="${label}"]`).dataset.category], 0);
        $("#seatTotal").textContent = selected.size ? `${selected.size} seat${selected.size > 1 ? "s" : ""} · ${money(total)}` : "Select seats";
        $("#continueSeats").disabled = !selected.size;
      }));
      $("#continueSeats").onclick = async () => {
        const button = $("#continueSeats"); button.disabled = true;
        try {
          const held = await api(`/api/shows/${showId}/lock`, { method: "POST", body: JSON.stringify({ seats: [...selected] }) });
          checkoutForm(showId, held);
        } catch (error) { toast(error.message); closeModal(); await selectSeats(showId, movieId); }
      };
    } catch (error) { toast(error.message); }
  }
  async function checkoutForm(showId, held) {
    const demoMode = window.MOVIE_MAGIC.paymentMode === "demo";
    const labels = { upi: "UPI", card: "Credit / debit card", netbanking: "Net banking" };
    const methodPanel = (method) => {
      if (!demoMode) return `<div class="payment-panel"><p class="payment-panel-title">${labels[method]}</p><p class="payment-security-note">Continue to Razorpay’s secure checkout to enter your payment details. Movie Magic does not collect or store your card, UPI, or bank credentials.</p></div>`;
      if (method === "upi") return `<div class="payment-panel"><p class="payment-panel-title">Pay using a UPI app</p><div class="upi-apps"><button type="button" class="upi-app active" data-upi-app="Google Pay"><span class="upi-app-mark gpay">G</span>Google Pay</button><button type="button" class="upi-app" data-upi-app="PhonePe"><span class="upi-app-mark phonepe">P</span>PhonePe</button><button type="button" class="upi-app" data-upi-app="Paytm"><span class="upi-app-mark paytm">P</span>Paytm</button><button type="button" class="upi-app" data-upi-app="Navi UPI"><span class="upi-app-mark navi">N</span>Navi UPI</button></div><label class="payment-field">Or enter UPI ID <input name="upi_id" autocomplete="off" placeholder="name@bank" pattern="[A-Za-z0-9._-]+@[A-Za-z0-9.-]+" title="Enter a valid UPI ID"></label></div>`;
      if (method === "card") return `<div class="payment-panel"><p class="payment-panel-title">Card details</p><label class="payment-field">Name on card<input name="card_name" autocomplete="cc-name" placeholder="Name as printed on card" required></label><label class="payment-field">Card number<input name="card_number" inputmode="numeric" autocomplete="off" placeholder="••••  ••••  ••••  ••••" minlength="12" maxlength="23" pattern="[0-9 ]{12,23}" required></label><div class="payment-field-row"><label class="payment-field">Expiry<input name="card_expiry" inputmode="numeric" autocomplete="off" placeholder="MM/YY" pattern="(0[1-9]|1[0-2])/[0-9]{2}" required></label><label class="payment-field">CVV<input name="card_cvv" type="password" inputmode="numeric" autocomplete="off" placeholder="•••" minlength="3" maxlength="4" pattern="[0-9]{3,4}" required></label></div><p class="payment-security-note">Demo only: use test details, never your real card. These fields are not sent to or stored by Movie Magic.</p></div>`;
      return `<div class="payment-panel"><p class="payment-panel-title">Choose your bank</p><label class="payment-field">Bank<select name="bank" required><option value="">Select a bank</option><option>State Bank of India</option><option>HDFC Bank</option><option>ICICI Bank</option><option>Axis Bank</option><option>Kotak Mahindra Bank</option><option>Other banks</option></select></label><p class="payment-security-note">You’ll be redirected to your bank’s secure page in a live checkout.</p></div>`;
    };
    const checkoutMarkup = () => {
      const method = state.checkoutMethod || state.paymentMethod;
      return `<p class="eyebrow">SECURE CHECKOUT</p><h2>Make it official.</h2><p class="modal-subtitle">Your seats are held for 5 minutes · Total <strong>${money(held.amount)}</strong></p><div class="checkout-methods" role="tablist" aria-label="Payment method">${Object.entries(labels).map(([key, label]) => `<button type="button" role="tab" aria-selected="${method === key}" class="checkout-method${method === key ? " active" : ""}" data-method="${key}"><span>${key === "upi" ? "⌁" : key === "card" ? "▰" : "▤"}</span>${label}</button>`).join("")}</div><form id="checkoutForm" novalidate>${methodPanel(method)}<p class="checkout-mode-note">${demoMode ? "Demo checkout · No real payment will be made." : "Payment details are securely handled by Razorpay."}</p><button id="payNow" class="button button-primary checkout-pay" type="submit">Pay ${money(held.amount)}</button></form><p class="checkout-footnote">Your booking is confirmed only after payment verification.</p>`;
    };
    state.checkoutMethod = state.paymentMethod;
    let selectedUpiApp = "Google Pay";
    const bindCheckout = () => {
      $$(".checkout-method").forEach((button) => button.addEventListener("click", () => {
        state.checkoutMethod = button.dataset.method;
        modal(checkoutMarkup());
        bindCheckout();
      }));
      $$(".upi-app").forEach((button) => button.addEventListener("click", () => {
        selectedUpiApp = button.dataset.upiApp;
        $$(".upi-app").forEach((app) => app.classList.toggle("active", app === button));
      }));
      $("#checkoutForm").addEventListener("submit", async (event) => {
        event.preventDefault();
        const form = event.currentTarget;
        const method = state.checkoutMethod;
        if (demoMode && method === "upi") {
          const upiId = $('input[name="upi_id"]', form);
          if (upiId.value && !upiId.checkValidity()) { upiId.reportValidity(); return; }
        } else if (demoMode && !form.reportValidity()) return;
        const button = $("#payNow"); button.disabled = true; button.textContent = "Preparing secure checkout…";
        try {
          const booking = await api("/api/bookings", { method: "POST", body: JSON.stringify({ lock_token: held.lock_token }) });
          if (booking.payment_mode === "demo") {
            const paymentLabel = method === "upi" ? selectedUpiApp : labels[method];
            modal(`<p class="eyebrow">DEMO ${esc(paymentLabel.toUpperCase())} PAYMENT</p><h2>Complete your payment.</h2><p class="modal-subtitle">No money will be charged. Choose a test result to finish this booking.</p><div class="demo-payment-result"><button class="button button-primary" id="demoSuccess">SUCCESS · Confirm booking</button><button class="button button-outline" id="demoFailure">FAILURE · Release seats</button></div>`);
            const completeDemo = async (outcome) => {
              try {
                const result = await api(`/api/bookings/${booking.booking_id}/demo-payment`, { method: "POST", body: JSON.stringify({ outcome, method }) });
                closeModal(); confirmation(result.reference, booking.booking_id);
              } catch (error) { toast(error.message); }
            };
            $("#demoSuccess").onclick = () => completeDemo("success");
            $("#demoFailure").onclick = () => completeDemo("failure");
          } else {
            await openRazorpay(booking);
          }
        } catch (error) { toast(error.message); button.disabled = false; button.textContent = `Pay ${money(held.amount)}`; }
      });
    };
    modal(checkoutMarkup());
    bindCheckout();
  }
  function openRazorpay(booking) {
    return new Promise((resolve, reject) => {
      const script = document.createElement("script"); script.src = "https://checkout.razorpay.com/v1/checkout.js";
      script.onerror = () => reject(new Error("Could not load Razorpay checkout."));
      script.onload = () => {
        const checkout = new Razorpay({ key: booking.key_id, order_id: booking.order_id, amount: booking.amount,
          currency: "INR", name: "Movie Magic", description: `Booking ${booking.reference}`,
          handler: async (response) => {
            try {
              const verified = await api(`/api/bookings/${booking.booking_id}/razorpay-verify`, { method: "POST", body: JSON.stringify(response) });
              closeModal(); confirmation(verified.reference, booking.booking_id); resolve();
            } catch (error) { toast(error.message); reject(error); }
          }, modal: { ondismiss: () => { toast("Checkout closed. Your temporary seat hold will expire shortly."); resolve(); } } });
        checkout.open();
      };
      document.head.appendChild(script);
    });
  }
  async function confirmation(reference, bookingId) {
    modal(`<p class="eyebrow">THE COUNTDOWN IS ON</p><h2>Your seats are yours.</h2><p class="modal-subtitle">Payment verified · Booking confirmed</p><div class="ticket-confirm"><span class="ticket-loading">Preparing your ticket…</span></div><button class="link-button" id="doneButton">Back to the movies</button>`);
    $("#doneButton").onclick = closeModal;
    try {
      const { booking } = await api(`/api/bookings/${bookingId}`);
      $(".ticket-confirm").innerHTML = `<div class="ticket-card"><div class="ticket-card-main"><div class="ticket-status"><span>CONFIRMED</span><small>ADMIT ONE</small></div><div class="ticket-movie">${esc(booking.movie_title)}</div><div class="ticket-grid"><div><small>THEATRE</small><strong>${esc(booking.theatre_name)}</strong><span>${esc(booking.city)} · ${esc(booking.screen_name)}</span></div><div><small>SHOW</small><strong>${esc(booking.show_date)}</strong><span>${esc(booking.show_time)}</span></div><div><small>SEATS</small><strong class="ticket-seats">${esc(booking.seat_labels)}</strong></div><div><small>TICKET ID</small><strong>${esc(booking.reference)}</strong></div></div></div><div class="ticket-card-qr"><img src="/api/bookings/${bookingId}/ticket-qr.png" alt="QR code for booking ${esc(reference)}"><small>SCAN AT ENTRY</small></div></div><div class="ticket-actions"><a class="button button-primary" href="/api/bookings/${bookingId}/ticket.pdf" download>Download ticket PDF</a></div>`;
    } catch (error) {
      $(".ticket-confirm").innerHTML = `<strong class="ticket-id">${esc(reference)}</strong><p class="form-note">Your booking is confirmed. Download your digital ticket.</p><a class="button button-primary" href="/api/bookings/${bookingId}/ticket.pdf">Download ticket PDF</a>`;
    }
  }
  async function adminDashboard() {
    try {
      const { summary, bookings } = await api("/api/admin/summary");
      const rows = bookings.map((booking) => `<tr><td>${esc(booking.reference)}</td><td>${esc(booking.name)}</td><td>${esc(booking.movie_title)}</td><td>${esc(booking.status)}</td><td>${money(booking.total_amount)}</td></tr>`).join("");
      modal(`<p class="eyebrow">MOVIE MAGIC · ADMINISTRATION</p><h2>Control room.</h2><p class="modal-subtitle">Manage the cinema experience.</p><div class="admin-stats">${Object.entries({ Movies: summary.movies, Theatres: summary.theatres, Customers: summary.customers, Bookings: summary.bookings, "Revenue · INR": money(summary.revenue_paise) }).map(([label, value]) => `<div class="admin-stat"><strong>${esc(value)}</strong><span>${esc(label)}</span></div>`).join("")}</div><div class="inline-actions"><button id="addMovie" class="button button-primary">Add movie</button><button id="addTheatre" class="button button-outline">Add theatre</button><button id="addShow" class="button button-outline">Add showtime</button><button id="adminLogout" class="button button-outline">Sign out</button></div><div style="overflow:auto"><table class="admin-table"><thead><tr><th>Reference</th><th>Customer</th><th>Movie</th><th>Status</th><th>Amount</th></tr></thead><tbody>${rows || "<tr><td colspan=5>No bookings yet.</td></tr>"}</tbody></table></div>`);
      $("#adminLogout").onclick = async () => { await api("/api/logout", { method: "POST", body: "{}" }); state.user = null; updateAccount(); closeModal(); };
      $("#addMovie").onclick = adminMovieForm;
      $("#addTheatre").onclick = adminTheatreForm;
      $("#addShow").onclick = adminShowForm;
    } catch (error) { toast(error.message); }
  }
  function adminMovieForm() {
    showForm("Add a movie.", "Add authorized metadata and image URLs.", `<label>Title<input name="title" required></label><label>Poster URL<input name="poster_url" type="url"></label><label>Trailer URL<input name="trailer_url" type="url"></label><label>Description<input name="description"></label><label>Genre<input name="genre" required placeholder="Drama, Thriller"></label><label>Language<input name="language" required></label><label>Duration (minutes)<input name="duration_minutes" type="number" value="120" required></label><label>Release date<input name="release_date" type="date" required></label><label>Cast<input name="cast"></label><label>Director<input name="director"></label><label>Rating (0–10)<input name="rating" type="number" min="0" max="10" step=".1" value="0"></label><label>Certification<select name="certification"><option>U/A</option><option>U</option><option>A</option><option>S</option></select></label><label>Status<select name="status"><option value="now_showing">Now showing</option><option value="upcoming">Upcoming</option></select></label>`, "Save movie", async (form) => {
      await api("/api/admin/movies", { method: "POST", body: JSON.stringify(Object.fromEntries(form)) });
      closeModal(); toast("Movie added."); await loadMovies();
    });
  }
  function adminTheatreForm() {
    showForm("Add a theatre.", "Add the venue and its screens.", `<label>Theatre name<input name="name" required></label><label>City<input name="city" required></label><label>Address<input name="address"></label><label>Facilities<input name="facilities" placeholder="Dolby Atmos, Parking"></label><label>Number of screens<input name="screens" type="number" min="1" max="12" value="2"></label>`, "Save theatre", async (form) => {
      await api("/api/admin/theatres", { method: "POST", body: JSON.stringify(Object.fromEntries(form)) });
      closeModal(); await loadCities(); toast("Theatre added.");
    });
  }
  async function adminShowForm() {
    try {
      const { movies } = await api("/api/movies");
      const movieOptions = movies.map((movie) => `<option value="${movie.id}">${esc(movie.title)}</option>`).join("");
      const cities = await api("/api/cities");
      const screens = await api("/api/admin/screens");
      const screenOptions = screens.screens.map((screen) => `<option value="${screen.id}">${esc(screen.city)} · ${esc(screen.theatre_name)} · ${esc(screen.name)} (ID ${screen.id})</option>`).join("");
      showForm("Schedule a show.", "Prices must be entered in paise (₹180 = 18000).", `<label>Movie<select name="movie_id">${movieOptions}</select></label><label>Screen<select name="screen_id" required>${screenOptions}</select></label><label>Date<input name="show_date" type="date" required></label><label>Time<input name="show_time" type="time" required></label><label>Regular · paise<input name="regular_price" type="number" value="18000"></label><label>Premium · paise<input name="premium_price" type="number" value="26000"></label><label>Recliner · paise<input name="recliner_price" type="number" value="38000"></label><p class="form-note">${esc(cities.cities.join(" · "))}. A new 80-seat layout will be generated.</p>`, "Create showtime", async (form) => {
        await api("/api/admin/shows", { method: "POST", body: JSON.stringify(Object.fromEntries(form)) });
        closeModal(); toast("Showtime and seat layout created.");
      });
    } catch (error) { toast(error.message); }
  }
  function bind() {
    updateAccount();
    $("#accountButton").addEventListener("click", () => state.user ? null : loginForm());
    $("#locationButton").addEventListener("click", openTheatreFinder);
    $("#citySelect").addEventListener("change", (event) => { state.city = event.target.value; loadMovies(); });
    $("#movieSearch").addEventListener("input", (event) => { state.search = event.target.value; loadMovies(); });
    $("#genreSelect").addEventListener("change", (event) => { state.genre = event.target.value; loadMovies(); });
    $("#languageSelect").addEventListener("change", (event) => { state.language = event.target.value; loadMovies(); });
    $$(".filter-tab").forEach((tab) => tab.addEventListener("click", () => {
      $$(".filter-tab").forEach((item) => item.classList.remove("active"));
      tab.classList.add("active"); state.status = tab.dataset.status; loadMovies();
    }));
    $("#movieGrid").addEventListener("click", (event) => {
      const button = event.target.closest("[data-movie]");
      if (button) { state.movieId = Number(button.dataset.movie); chooseShow(state.movieId); }
    });
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape") closeModal();
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") { event.preventDefault(); $("#movieSearch").focus(); }
    });
    loadCities().then(loadMovies).catch((error) => toast(error.message));
  }
  bind();
})();
