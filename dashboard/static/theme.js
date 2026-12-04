/* Aplica el tema guardado antes de pintar la página (evita el destello claro/oscuro). */
(function () {
  "use strict";
  try {
    var tema = localStorage.getItem("movigo-tema");
    if (tema === "light" || tema === "dark") document.documentElement.setAttribute("data-theme", tema);
  } catch (e) { /* almacenamiento no disponible: se usa el tema del sistema */ }
})();
