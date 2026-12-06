// Compatibility entry point. The current release uses reconciled global inputs.
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
const iso3ByIso2 = {
  AL: "ALB", AD: "AND", AR: "ARG", AM: "ARM", AT: "AUT", AZ: "AZE",
  BE: "BEL", BA: "BIH", BR: "BRA", BG: "BGR", CL: "CHL", CN: "CHN",
  CO: "COL", CR: "CRI", HR: "HRV", CY: "CYP", CZ: "CZE", DK: "DNK",
  EC: "ECU", EE: "EST", FO: "FRO", FI: "FIN", FR: "FRA", GE: "GEO",
  DE: "DEU", GR: "GRC", GL: "GRL", HU: "HUN", IS: "ISL", IE: "IRL",
  IL: "ISR", IT: "ITA", KZ: "KAZ", XK: "XKX", KG: "KGZ", LV: "LVA",
  LI: "LIE", LT: "LTU", LU: "LUX", MT: "MLT", MD: "MDA", ME: "MNE",
  NL: "NLD", MK: "MKD", NO: "NOR", PK: "PAK", PE: "PER", PH: "PHL",
  PL: "POL", PT: "PRT", QA: "QAT", RO: "ROU", SA: "SAU", RS: "SRB",
  SK: "SVK", SI: "SVN", ES: "ESP", SE: "SWE", CH: "CHE", TJ: "TJK",
  TT: "TTO", TR: "TUR", UA: "UKR", GB: "GBR", US: "USA", UY: "URY",
  DZ: "DZA", AO: "AGO", BJ: "BEN", BW: "BWA", BF: "BFA", BI: "BDI",
  CM: "CMR", CV: "CPV", CF: "CAF", TD: "TCD", CG: "COG", CD: "COD",
  DJ: "DJI", EG: "EGY", GQ: "GNQ", ER: "ERI", SZ: "SWZ", ET: "ETH",
  GA: "GAB", GM: "GMB", GH: "GHA", GN: "GIN", CI: "CIV", KE: "KEN",
  LS: "LSO", LR: "LBR", LY: "LBY", MG: "MDG", MW: "MWI", ML: "MLI",
  MR: "MRT", MU: "MUS", MA: "MAR", MZ: "MOZ", NA: "NAM", NE: "NER",
  NG: "NGA", RE: "REU", RW: "RWA", SN: "SEN", SC: "SYC", SL: "SLE",
  SO: "SOM", ZA: "ZAF", SS: "SSD", SD: "SDN", TZ: "TZA", TG: "TGO",
  TN: "TUN", UG: "UGA", ZM: "ZMB", ZW: "ZWE", CA: "CAN", MX: "MEX"
};
const result = spawnSync("python3", [fileURLToPath(new URL("./build_global_release.py", import.meta.url)), ...process.argv.slice(2)], {stdio:"inherit"});
process.exit(result.status ?? 1);
