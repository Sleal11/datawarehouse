(function () {
  "use strict";
  try {
    var tema = localStorage.getItem("movigo-tema");
    if (tema === "light" || tema === "dark") document.documentElement.setAttribute("data-theme", tema);
  } catch (e) {}
})();
