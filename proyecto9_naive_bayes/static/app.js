// Interfaz: solo envía datos a la API y muestra lo que ésta responde (no calcula nada estadístico).
const API = ""; // misma URL del servidor. Para otro servidor: "https://mi-api.onrender.com"
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
let sesion = { token: null, rol: null, username: null };

function guardar() { sessionStorage.setItem("sesion", JSON.stringify(sesion)); }
function cargar() { try { const s = JSON.parse(sessionStorage.getItem("sesion")); if (s && s.token) sesion = s; } catch (e) {} }

function mostrarMsg(el, texto, tipo, errores) {
  let html = esc(texto);
  if (errores && errores.length) html += "<ul>" + errores.map((e) => `<li><b>${esc(e.campo)}</b>: ${esc(e.detalle)}</li>`).join("") + "</ul>";
  el.className = "mensaje " + (tipo || "");
  el.innerHTML = html;
}

async function api(ruta, { method = "GET", body, form } = {}) {
  const headers = {};
  if (sesion.token) headers["Authorization"] = "Bearer " + sesion.token;
  let payload;
  if (form) { payload = new URLSearchParams(form); }
  else if (body) { headers["Content-Type"] = "application/json"; payload = JSON.stringify(body); }
  let resp;
  try { resp = await fetch(API + ruta, { method, headers, body: payload }); }
  catch (e) { throw { mensaje: "No se pudo conectar con el servidor", errores: [] }; }
  const data = await resp.json().catch(() => ({ estado: "error", mensaje: "Respuesta no válida del servidor" }));
  if (resp.status === 401 && sesion.token) { cerrarSesion(); }
  if (!resp.ok || data.estado === "error") throw { mensaje: data.mensaje || "Error", errores: data.errores || [] };
  return data;
}

// ------------------------------------------------------------ sesión / vistas
function actualizarVistas() {
  const logueado = !!sesion.token;
  $("vista-login").classList.toggle("oculto", logueado);
  $("vista-app").classList.toggle("oculto", !logueado);
  $("barra-usuario").classList.toggle("oculto", !logueado);
  if (logueado) {
    $("info-usuario").textContent = `${sesion.username} (${sesion.rol})`;
    const admin = sesion.rol === "admin";
    $("tab-usuarios").classList.toggle("oculto", !admin);
    $("lbl-todos").classList.toggle("oculto", !admin);
  }
}
function cerrarSesion() { sesion = { token: null, rol: null, username: null }; guardar(); actualizarVistas(); }
$("btn-salir").onclick = cerrarSesion;
$("ir-registro").onclick = (e) => { e.preventDefault(); $("form-registro").classList.toggle("oculto"); };

$("form-login").onsubmit = async (e) => {
  e.preventDefault();
  const u = $("login-user").value.trim(), p = $("login-pass").value;
  if (!u || !p) return mostrarMsg($("msg-login"), "Ingresa usuario y contraseña", "error");
  try {
    const r = await api("/login", { method: "POST", form: { username: u, password: p } });
    sesion = { token: r.access_token, rol: r.resultados.rol, username: r.resultados.username };
    guardar(); $("msg-login").textContent = ""; $("login-pass").value = "";
    actualizarVistas();
  } catch (err) { mostrarMsg($("msg-login"), err.mensaje, "error", err.errores); }
};

$("form-registro").onsubmit = async (e) => {
  e.preventDefault();
  const u = $("reg-user").value.trim(), p = $("reg-pass").value;
  if (u.length < 3 || p.length < 8) return mostrarMsg($("msg-login"), "Usuario mínimo 3 caracteres y contraseña mínimo 8", "error");
  try {
    await api("/register", { method: "POST", body: { username: u, password: p } });
    mostrarMsg($("msg-login"), "Cuenta creada. Ya puedes iniciar sesión.", "ok");
    $("form-registro").classList.add("oculto");
  } catch (err) { mostrarMsg($("msg-login"), err.mensaje, "error", err.errores); }
};

// ------------------------------------------------------------------ pestañas
document.querySelectorAll("#tabs button").forEach((b) => (b.onclick = () => {
  document.querySelectorAll("#tabs button").forEach((x) => x.classList.toggle("activo", x === b));
  const t = b.dataset.tab;
  $("tab-analisis").classList.toggle("oculto", t !== "analisis");
  $("tab-historial").classList.toggle("oculto", t !== "historial");
  $("tab-usuarios-panel").classList.toggle("oculto", t !== "usuarios");
  if (t === "historial") cargarHistorial();
  if (t === "usuarios") cargarUsuarios();
}));

// ----------------------------------------------------------------- CSV
function detectarSep(linea) {
  const c = { ",": 0, ";": 0, "\t": 0 };
  for (const ch of linea) if (ch in c) c[ch]++;
  return Object.keys(c).sort((a, b) => c[b] - c[a])[0];
}
function parsearCSV(texto) {
  const lineas = texto.split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
  if (!lineas.length) return { cabecera: [], filas: [] };
  const sep = detectarSep(lineas[0]);
  const celdas = lineas.map((l) => l.split(sep).map((c) => c.trim()));
  return { cabecera: celdas[0], filas: celdas.slice(1) };
}
function actualizarColumnas() {
  const { cabecera } = parsearCSV($("csv").value);
  const previo = $("col-clase").value;
  $("col-clase").innerHTML = cabecera.map((c, i) => `<option value="${i}">${esc(c)}</option>`).join("");
  $("col-clase").value = previo && previo < cabecera.length ? previo : String(Math.max(cabecera.length - 1, 0));
}
$("csv").addEventListener("input", actualizarColumnas);
$("btn-ejemplo").onclick = async () => {
  const t = await (await fetch("/static/ejemplos/iris.csv")).text();
  $("csv").value = t.trim(); $("nombre").value = "Iris (ejemplo)";
  $("nuevas").value = "5.0,3.4,1.5,0.2\n6.0,2.9,4.5,1.5\n6.9,3.1,5.8,2.1";
  actualizarColumnas();
};
$("archivo").onchange = (e) => {
  const f = e.target.files[0]; if (!f) return;
  const r = new FileReader();
  r.onload = () => { $("csv").value = String(r.result).trim(); actualizarColumnas(); };
  r.readAsText(f);
};

// ------------------------------------------------------------- análisis
function construirPeticion() {
  const { cabecera, filas } = parsearCSV($("csv").value);
  const errores = [];
  if (cabecera.length < 2) errores.push({ campo: "csv", detalle: "Se requiere un encabezado con al menos 2 columnas (variables + clase)" });
  if (!filas.length) errores.push({ campo: "csv", detalle: "No hay filas de datos" });
  if (errores.length) throw { mensaje: "Revisa los datos", errores };
  const ic = parseInt($("col-clase").value, 10);
  const X = [], y = [];
  filas.forEach((f, i) => {
    if (f.length !== cabecera.length) errores.push({ campo: "fila " + (i + 2), detalle: `tiene ${f.length} columnas, se esperaban ${cabecera.length}` });
    const nums = [];
    f.forEach((v, j) => { if (j !== ic) { const n = Number(v); if (v === "" || !isFinite(n)) errores.push({ campo: `fila ${i + 2}, columna ${cabecera[j]}`, detalle: `valor no numérico: "${v}"` }); nums.push(n); } });
    X.push(nums); y.push(f[ic]);
  });
  const prop = Number($("prop").value), suav = Number($("suav").value);
  if (!(prop >= 0 && prop <= 0.5)) errores.push({ campo: "proporción de prueba", detalle: "debe estar entre 0 y 0.5" });
  if (!(suav >= 0 && suav <= 1)) errores.push({ campo: "suavizado", detalle: "debe estar entre 0 y 1" });
  const nuevas = $("nuevas").value.split(/\r?\n/).map((l) => l.trim()).filter(Boolean).map((l, i) => {
    return l.split(/[,;\t]/).map((v) => { const n = Number(v.trim()); if (!isFinite(n) || v.trim() === "") errores.push({ campo: "nueva observación " + (i + 1), detalle: `valor no numérico: "${v}"` }); return n; });
  });
  if (errores.length) throw { mensaje: "Hay errores en el formulario", errores: errores.slice(0, 10) };
  return {
    nombre: $("nombre").value.trim() || "Análisis",
    nombres_variables: cabecera.filter((_, j) => j !== ic),
    caracteristicas: X, etiquetas: y,
    nuevas_observaciones: nuevas.length ? nuevas : null,
    suavizado: suav, proporcion_prueba: prop,
    semilla: $("semilla").value === "" ? null : parseInt($("semilla").value, 10),
  };
}
$("btn-analizar").onclick = async () => {
  $("resultados").innerHTML = "";
  try {
    const body = construirPeticion();
    mostrarMsg($("msg-analisis"), "Procesando…", "");
    const r = await api("/naive-bayes/analizar", { method: "POST", body });
    mostrarMsg($("msg-analisis"), `${r.mensaje} (id ${r.resultados.id_analisis})`, "ok");
    $("resultados").innerHTML = renderResultados(r.resultados);
  } catch (err) { mostrarMsg($("msg-analisis"), err.mensaje, "error", err.errores); }
};

function tabla(cab, filas) {
  return `<div class="tabla-scroll"><table><thead><tr>${cab.map((c) => `<th>${esc(c)}</th>`).join("")}</tr></thead><tbody>${filas.map((f) => `<tr>${f.map((c) => `<td>${c}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
}
const pct = (v) => (v * 100).toFixed(1) + "%";

function renderResultados(R) {
  const ev = R.evaluacion, m = R.modelo, clases = R.resumen.clases, vars = m.variables;
  let h = `<div class="tarjeta"><h2>Resultados</h2><div class="kpis">
    <div class="kpi"><b>${pct(ev.exactitud)}</b>Exactitud (${esc(ev.conjunto)})</div>
    <div class="kpi"><b>${R.resumen.n_observaciones_total}</b>Observaciones</div>
    <div class="kpi"><b>${R.resumen.n_variables}</b>Variables</div>
    <div class="kpi"><b>${clases.length}</b>Clases</div>
    <div class="kpi"><b>${pct(ev.promedio_macro.f1)}</b>F1 macro</div></div>`;
  h += `<h3>Probabilidades a priori</h3>` + tabla(["Clase", "P(clase)"], clases.map((c) => [esc(c), m.probabilidades_a_priori[c].toFixed(4)]));
  h += `<h3>Medias por clase</h3>` + tabla(["Clase", ...vars], clases.map((c) => [esc(c), ...vars.map((v) => m.medias[c][v])]));
  h += `<h3>Varianzas por clase</h3>` + tabla(["Clase", ...vars], clases.map((c) => [esc(c), ...vars.map((v) => m.varianzas[c][v])]));
  const cm = ev.matriz_confusion;
  h += `<h3>Matriz de confusión (filas = real, columnas = predicha)</h3><div class="cm">` +
    tabla(["Real \\ Predicha", ...cm.etiquetas], cm.valores.map((fila, i) => [esc(cm.etiquetas[i]), ...fila.map((v, j) => (i === j ? `<span class="diag">${v}</span>` : v))])) + `</div>`;
  h += `<h3>Métricas por clase</h3>` + tabla(["Clase", "Precisión", "Recall", "F1", "Soporte"],
    Object.entries(ev.metricas_por_clase).map(([c, v]) => [esc(c), v.precision.toFixed(3), v.recall.toFixed(3), v.f1.toFixed(3), v.soporte]));
  if (R.predicciones_nuevas.length) {
    h += `<h3>Clasificación de nuevas observaciones</h3>` + tabla(["Observación", "Clase predicha", ...clases.map((c) => "P(" + c + ")")],
      R.predicciones_nuevas.map((p) => [esc(p.observacion.join(", ")), `<b>${esc(p.clase_predicha)}</b>`, ...clases.map((c) => {
        const v = p.probabilidades[c]; return `${pct(v)}<div class="barra"><i style="width:${v * 100}%"></i></div>`; })]));
  }
  return h + "</div>";
}

// -------------------------------------------------------------- historial
async function cargarHistorial() {
  $("detalle-historial").innerHTML = "";
  try {
    const todos = sesion.rol === "admin" ? $("chk-todos").checked : false;
    const r = await api("/naive-bayes/analisis" + (sesion.rol === "admin" ? "?todos=" + todos : ""));
    const datos = r.resultados;
    $("msg-historial").textContent = "";
    $("lista-historial").innerHTML = datos.length ? tabla(["ID", "Usuario", "Nombre", "Fecha (UTC)", "Obs.", "Exactitud", ""],
      datos.map((a) => [a.id, esc(a.usuario), esc(a.nombre), esc(a.fecha.replace("T", " ").slice(0, 19)), a.n_observaciones, pct(a.exactitud),
        `<button class="chico" data-ver="${a.id}">Ver</button> <button class="chico peligro" data-del="${a.id}">Eliminar</button>`])) : "<p class='ayuda'>Aún no hay análisis guardados.</p>";
    $("lista-historial").querySelectorAll("[data-ver]").forEach((b) => (b.onclick = () => verAnalisis(b.dataset.ver)));
    $("lista-historial").querySelectorAll("[data-del]").forEach((b) => (b.onclick = () => eliminarAnalisis(b.dataset.del)));
  } catch (err) { mostrarMsg($("msg-historial"), err.mensaje, "error", err.errores); }
}
$("chk-todos").onchange = cargarHistorial;
async function verAnalisis(id) {
  try { const r = await api("/naive-bayes/analisis/" + id); $("detalle-historial").innerHTML = renderResultados(r.resultados.resultados); }
  catch (err) { mostrarMsg($("msg-historial"), err.mensaje, "error", err.errores); }
}
async function eliminarAnalisis(id) {
  if (!confirm("¿Eliminar el análisis " + id + "?")) return;
  try { await api("/naive-bayes/analisis/" + id, { method: "DELETE" }); cargarHistorial(); }
  catch (err) { mostrarMsg($("msg-historial"), err.mensaje, "error", err.errores); }
}

// --------------------------------------------------------------- usuarios
async function cargarUsuarios() {
  try {
    const r = await api("/users");
    $("lista-usuarios").innerHTML = tabla(["ID", "Usuario", "Rol", "Activo", "Análisis", "Acciones"], r.resultados.map((u) => [
      u.id, esc(u.username), esc(u.rol), u.activo ? "sí" : "no", u.n_analisis,
      `<button class="chico secundario" data-rol="${u.id}" data-nuevo="${u.rol === "admin" ? "usuario" : "admin"}">Hacer ${u.rol === "admin" ? "usuario" : "admin"}</button>
       <button class="chico secundario" data-act="${u.id}" data-valor="${!u.activo}">${u.activo ? "Desactivar" : "Activar"}</button>
       <button class="chico peligro" data-borrar="${u.id}">Eliminar</button>`]));
    const L = $("lista-usuarios");
    L.querySelectorAll("[data-rol]").forEach((b) => (b.onclick = () => accionUsuario(b.dataset.rol, "PUT", { rol: b.dataset.nuevo })));
    L.querySelectorAll("[data-act]").forEach((b) => (b.onclick = () => accionUsuario(b.dataset.act, "PUT", { activo: b.dataset.valor === "true" })));
    L.querySelectorAll("[data-borrar]").forEach((b) => (b.onclick = () => confirm("¿Eliminar usuario y sus análisis?") && accionUsuario(b.dataset.borrar, "DELETE")));
  } catch (err) { mostrarMsg($("msg-usuarios"), err.mensaje, "error", err.errores); }
}
async function accionUsuario(id, method, body) {
  try { const r = await api("/users/" + id, { method, body }); mostrarMsg($("msg-usuarios"), r.mensaje, "ok"); cargarUsuarios(); }
  catch (err) { mostrarMsg($("msg-usuarios"), err.mensaje, "error", err.errores); }
}
$("form-nuevo-usuario").onsubmit = async (e) => {
  e.preventDefault();
  const u = $("nu-user").value.trim(), p = $("nu-pass").value;
  if (u.length < 3 || p.length < 8) return mostrarMsg($("msg-usuarios"), "Usuario mínimo 3 caracteres y contraseña mínimo 8", "error");
  try { const r = await api("/users", { method: "POST", body: { username: u, password: p, rol: $("nu-rol").value } });
    mostrarMsg($("msg-usuarios"), r.mensaje, "ok"); $("nu-user").value = ""; $("nu-pass").value = ""; cargarUsuarios(); }
  catch (err) { mostrarMsg($("msg-usuarios"), err.mensaje, "error", err.errores); }
};

cargar(); actualizarVistas();
