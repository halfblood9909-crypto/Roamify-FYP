// Original generated travel concepts; never supplier/property photographs.
export const travelArt = {
  lake: { src: '/images/roamify-hero.png', alt: 'Generated northern Pakistan lake and mountain travel concept', caption: 'Into the mountains', position: 'center' },
  forest: { src: '/images/pine-retreat-v1.png', alt: 'Generated pine-forest retreat concept with a fictional mountain lodge', caption: 'A slower kind of morning', position: 'center' },
  road: { src: '/images/mountain-road-v1.png', alt: 'Generated mountain road and river-valley travel concept', caption: 'Take the scenic way', position: 'center' },
  city: { src: '/images/lahore-courtyard-v1.png', alt: 'Generated Lahore-inspired Mughal architecture and courtyard concept', caption: 'Stories around every corner', position: 'center' },
};
export function destinationArt(destination) {
  if (destination === 'Swat') return { ...travelArt.forest, position: '18% center' };
  if (destination === 'Murree') return { ...travelArt.forest, position: '78% center' };
  return travelArt[{ Hunza: 'lake', Skardu: 'road', Murree: 'forest', Swat: 'forest', Lahore: 'city' }[destination] || 'lake'];
}
export function activityArt(name, destination) {
  if (destination === 'Lahore') return travelArt.city;
  if (/park|pine|point/i.test(name)) return travelArt.forest;
  return destinationArt(destination);
}
