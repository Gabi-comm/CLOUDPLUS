/* Demo sign-in for the static site (no backend).
   These are TEST accounts only: anyone can read them in this file.
   Real accounts need a server (e.g. an API in front of RDS).

   Where the session lives: sessionStorage when the browser allows it. The Rivan Console's
   S3 website endpoint serves pages in a sandbox (no storage, no cookies), so there the
   session rides along in the page address instead (#as=...), and this file adds it to the
   site's own links. */
(function () {
  var ACCOUNTS = {
    "admin@rivan.test": { pass: "pass", role: "admin", name: "Admin" },
    "user@rivan.test":  { pass: "pass", role: "buyer", name: "User" }
  };
  var KEY = "forsale.session";
  var HASH = "#as=";

  var storageOk = (function () {
    try { sessionStorage.setItem(KEY + ".t", "1"); sessionStorage.removeItem(KEY + ".t"); return true; }
    catch (e) { return false; }
  })();

  function fromHash() {
    var h = location.hash;
    if (h.indexOf(HASH) !== 0) return null;
    try { return JSON.parse(decodeURIComponent(h.slice(HASH.length))); } catch (e) { return null; }
  }
  function read() {
    if (storageOk) {
      try { var s = JSON.parse(sessionStorage.getItem(KEY)); if (s) return s; } catch (e) {}
    }
    return fromHash();
  }
  function write(s) {
    if (storageOk) { try { sessionStorage.setItem(KEY, JSON.stringify(s)); } catch (e) {} }
  }
  function clear() {
    if (storageOk) { try { sessionStorage.removeItem(KEY); } catch (e) {} }
  }
  /* A link to one of the site's pages, carrying the session when storage isn't available. */
  function withSession(url, s) {
    url = String(url).split("#")[0];
    return s && !storageOk ? url + HASH + encodeURIComponent(JSON.stringify(s)) : url;
  }
  function go(url, s, replace) {
    var u = withSession(url, s);
    if (replace) location.replace(u); else location.href = u;
  }
  function homeFor(s) { return s && s.role === "admin" ? "admin.html" : "user.html"; }

  window.Auth = {
    session: read,

    /* Call in <head>. need: "any" (signed in) or "admin". */
    guard: function (need) {
      var s = read();
      if (!s) { go("signin.html", null, true); return; }
      if (need === "admin" && s.role !== "admin") { go("user.html", s, true); }
    },

    /* Call in <head> of sign-in/sign-up: skip the form if already signed in. */
    redirectIfSignedIn: function () {
      var s = read();
      if (s) go(homeFor(s), s, true);
    },

    signIn: function (email, pass) {
      var a = ACCOUNTS[String(email).trim().toLowerCase()];
      if (!a || a.pass !== pass) return false;
      var s = { email: String(email).trim().toLowerCase(), role: a.role, name: a.name };
      write(s);
      go(homeFor(s), s);
      return true;
    },

    /* Sign-up isn't stored anywhere yet: it signs the visitor in as a Buyer for this tab. */
    signUpAsBuyer: function (name, email) {
      var s = { email: String(email).trim().toLowerCase(), role: "buyer", name: name || "Buyer" };
      write(s);
      go("user.html", s);
    },

    signOut: function () { clear(); go("index.html", null); }
  };

  document.addEventListener("DOMContentLoaded", function () {
    var s = read();

    /* Keep the session on links between the site's own pages. */
    if (s && !storageOk) {
      document.querySelectorAll("a[href]").forEach(function (el) {
        var href = el.getAttribute("href");
        if (el.hasAttribute("data-signout") || /^([a-z]+:|\/\/|#)/i.test(href) || !/\.html(#.*)?$/i.test(href)) return;
        el.setAttribute("href", withSession(href, s));
      });
    }

    var inForm = document.getElementById("signin-form");
    if (inForm) inForm.addEventListener("submit", function (e) {
      e.preventDefault();
      var f = inForm.elements;
      var ok = Auth.signIn(f["email"].value, f["password"].value);
      var err = document.getElementById("signin-error");
      if (!ok && err) { err.hidden = false; f["password"].value = ""; f["password"].focus(); }
    });

    var upForm = document.getElementById("signup-form");
    if (upForm) upForm.addEventListener("submit", function (e) {
      e.preventDefault();
      var f = upForm.elements, err = document.getElementById("signup-error");
      if (f["password"].value !== f["confirm"].value) {
        if (err) err.hidden = false;
        f["confirm"].focus();
        return;
      }
      Auth.signUpAsBuyer(f["fullname"].value, f["email"].value);
    });

    document.querySelectorAll("[data-signout]").forEach(function (el) {
      el.addEventListener("click", function (e) { e.preventDefault(); Auth.signOut(); });
    });
    document.querySelectorAll("[data-who]").forEach(function (el) {
      if (s) el.textContent = s.email + " (" + (s.role === "admin" ? "Admin" : "Buyer") + ")";
    });
    document.querySelectorAll("[data-admin-only]").forEach(function (el) {
      el.hidden = !(s && s.role === "admin");
    });
  });
})();
