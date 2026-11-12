// Set this to the IP the Pico prints when it connects. Leave "" for demo only.
var PICO_IP = "";
var N = 12;
// seats 2-12 are demo data; seat 1 comes from the Pico
var seats = [0,1,1,2,0,1,0,0,1,2,1,0].map(function(s){return {s:s, bag:s==2?25*60:0}});
seats[0] = {s:0, bag:0};
var live = false;
var NAMES = ["free","occupied","alert"];

function render(){
  var gs = document.getElementById("g-staff"), gu = document.getElementById("g-stu");
  gs.innerHTML = ""; gu.innerHTML = "";
  var f = 0, a = 0, al = [];
  seats.forEach(function(x, i){
    var n = i + 1;
    if (x.s == 0) f++;
    if (x.s == 2) { a++; al.push([n, Math.max(1, Math.round(x.bag/60))]); }
    var b = document.createElement("div");
    b.className = "seat " + (x.s==1 ? "occ" : x.s==2 ? "alert" : "");
    b.setAttribute("aria-label", "Seat " + n + ": " + NAMES[x.s]);
    b.innerHTML = n + (x.s==2 ? "<small>" + al[al.length-1][1] + " min</small>" : "");
    gs.appendChild(b);
    var d = document.createElement("div");
    d.className = "seat " + (x.s==0 ? "" : "stu-occ");
    d.setAttribute("aria-label", "Seat " + n + ": " + (x.s==0 ? "free" : "occupied"));
    d.textContent = n;
    gu.appendChild(d);
  });
  document.getElementById("c-stu").textContent = f + " of " + N + " seats free";
  document.getElementById("c-staff").textContent = f + " free · " + (N-f-a) + " occupied · " + a + " alert";
  document.getElementById("alerts").innerHTML = "<h2>Needs attention</h2>" + (a
    ? "<ul>" + al.map(function(r){return "<li>Seat " + r[0] + ": bag only for " + r[1] + " min. Move the bag to the shelf.</li>"}).join("") + "</ul>"
    : "<p>No alerts.</p>");
  document.getElementById("sub").textContent = PICO_IP
    ? (live ? "Seat 1 live from the sensor; other seats are demo data" : "Cannot reach the sensor at " + PICO_IP)
    : "Demo data";
}

function poll(){
  if (!PICO_IP) return;
  fetch("http://" + PICO_IP + "/")
    .then(function(r){return r.json()})
    .then(function(j){
      seats[0] = {s: Math.max(0, NAMES.indexOf(j.state)), bag: j.bag_s};
      live = true; render();
    })
    .catch(function(){ live = false; render(); });
}

function tab(staff){
  document.getElementById("stu").hidden = staff;
  document.getElementById("staff").hidden = !staff;
  document.getElementById("t-stu").setAttribute("aria-selected", !staff);
  document.getElementById("t-staff").setAttribute("aria-selected", staff);
}
document.getElementById("t-stu").onclick = function(){tab(false)};
document.getElementById("t-staff").onclick = function(){tab(true)};
render(); poll(); setInterval(poll, 10000);
