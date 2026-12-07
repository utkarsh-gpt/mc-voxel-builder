import fs from "fs";
import { parseVoxelArt } from "../../../viewer/js/loader.js";
for (const f of fs.readdirSync("./export")) {
  const d = JSON.parse(fs.readFileSync("./export/" + f));
  try { const r = parseVoxelArt(d); const n = r.stats.blockCount, pal = r.stats.paletteSize;
        const ids = Object.values(d.palette).map(p => p.id); 
        console.log("OK", f, "size", JSON.stringify(d.size), "blocks", n, "palette", pal, "glass", ids.filter(i => i.includes("glass")).length, "creaking", ids.includes("creaking_heart")); }
  catch (e) { console.log("FAIL", f, e.message); }
}
