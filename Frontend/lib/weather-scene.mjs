const groups = {
  sunny: [0], partly: [1, 2], cloudy: [3], fog: [45, 48],
  drizzle: [51, 53, 55, 56, 57], rain: [61, 63, 65, 66, 67, 80, 81, 82],
  snow: [71, 73, 75, 77, 85, 86], storm: [95, 96, 97, 99],
};
const byCode = new Map(Object.entries(groups).flatMap(([kind,codes]) => codes.map(code => [code,kind])));

export function weatherScene(code) {
  return byCode.get(code) ?? 'unknown';
}
