// Every estimate comes from the paired evaluation. No individual rows are served.
(() => {
  const picker = document.getElementById("brand");
  const live = document.getElementById("rank-status");
  const container = document.getElementById("rank-list");
  const title = {
    watch: "Watch alone",
    mass: "Weight alone",
    no_watch: "Weight, height and age",
    reference: "Four inputs · lab target",
    distilled: "Four inputs · model target",
  };
  function signed(x) {
    return (x > 0 ? "+" : "") + x.toFixed(2).replace("-", "−");
  }
  function part(tag, text, cls) {
    const node = document.createElement(tag);
    node.textContent = text;
    if (cls) node.className = cls;
    return node;
  }
  function render(data) {
    const d = data.methods[picker.value];
    const gap = d.reference;
    live.textContent = picker.value + " · The lab-trained model differs from the watch by " +
      signed(gap.vs_watch_pp) + " percentage points and from weight alone by " +
      signed(gap.vs_mass_pp) + " points.";
    container.replaceChildren();
    for (const [key, label] of Object.entries(title)) {
      const v = d[key], item = part("div", "", "rank-item");
      const track = part("div", "", "rank-track");
      const fill = part("i", "");
      fill.style.width = v.concordance + "%";
      track.append(fill);
      track.setAttribute("aria-hidden", "true");
      const detail = key === "watch" ? "Reference" :
        signed(v.vs_watch_pp) + " pp  [" + v.target_bootstrap_95.map(signed).join(", ") + "]";
      item.append(part("span", label), track, part("b", v.concordance.toFixed(2) + "%"),
                  part("span", detail, "rank-delta"));
      container.append(item);
    }
  }
  picker.disabled = true;
  fetch("rank-results.json")
    .then(response => {
      if (!response.ok) throw new Error("Results unavailable");
      return response.json();
    })
    .then(data => {
      const restore = () => {
        const brand = new URL(location.href).searchParams.get("brand");
        picker.value = Object.hasOwn(data.methods, brand) ? brand : "Apple";
        render(data);
      };
      window.addEventListener("popstate", restore);
      restore();
      picker.disabled = false;
      picker.addEventListener("change", () => {
        const url = new URL(location.href);
        url.searchParams.set("brand", picker.value);
        url.hash = "ordering";
        history.pushState(null, "", url);
        render(data);
      });
      picker.addEventListener("keydown", (event) => {
        if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
        if (event.key !== "Home" && event.key !== "End") return;
        event.preventDefault();
        const index = event.key === "Home" ? 0 : picker.options.length - 1;
        if (picker.selectedIndex === index) return;
        picker.selectedIndex = index;
        picker.dispatchEvent(new Event("change", { bubbles: true }));
      });
    })
    .catch(() => {
      live.textContent = "The ranking table could not load. Open the methods link for the full comparison.";
    });
})();
