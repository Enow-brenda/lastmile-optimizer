export const DEMO_AGENTS = [
  { agent_id: "AG00075", name: "AG00075 (Douala - city_1)", base_city: "city_1", primary_vehicle: "motorcycle", age: 28, rating_mean: 4.62 },
  { agent_id: "AG00110", name: "AG00110 (Yaounde - city_2)", base_city: "city_2", primary_vehicle: "motorcycle", age: 30, rating_mean: 4.61 },
  { agent_id: "AG00149", name: "AG00149 (Bafoussam - city_3)", base_city: "city_3", primary_vehicle: "motorcycle", age: 30, rating_mean: 4.59 },
  { agent_id: "AG00242", name: "AG00242 (Bamenda - city_5)", base_city: "city_5", primary_vehicle: "motorcycle", age: 30, rating_mean: 4.63 },
  { agent_id: "AG00287", name: "AG00287 (Kribi - city_6)", base_city: "city_6", primary_vehicle: "motorcycle", age: 30, rating_mean: 4.65 },
];

export const DEMO_AGENT_IDS = new Set(DEMO_AGENTS.map(a => a.agent_id));
