import { slug } from './data';

// Section manifest. Brand names match the data files' keys exactly (window.ADS, window.REGIONAL);
// slugs are the URL form. Lookup brands are dynamic (lookups/index.json).
export const ADS_BRANDS = ['GIVA', 'Palmonas', 'The Amethyst Store', 'Indriya', 'Grüns'].map((name) => ({ name, slug: slug(name) }));
export const REGIONAL_BRANDS = ['Malabar', 'GRT', 'Kalyan Jewellers', 'Joy Alukkas', 'Jos Alukkas', 'Bhima', 'Khazana', 'Lalitha', 'Thangamayil']
  .map((name) => ({ name, slug: slug(name) }));

// Brand logos we hold (Instagram profile photos saved by the lookup service).
export const LOGOS = {
  palmonas: 'lookups/avatars/_brand_palmonas_official.jpg',
  malabar: 'lookups/avatars/_brand_malabargoldanddiamonds.jpg',
  grt: 'lookups/avatars/_brand_grtjewellers.jpg',
  'kalyan-jewellers': 'lookups/avatars/_brand_kalyanjewellers_official.jpg',
  'joy-alukkas': 'lookups/avatars/_brand_joyalukkas.jpg',
  'jos-alukkas': 'lookups/avatars/_brand_josalukkas.jpg',
  bhima: 'lookups/avatars/_brand_bhimajewelleryofficial.jpg',
  khazana: 'lookups/avatars/_brand_khazanajewellery.jpg',
  lalitha: 'lookups/avatars/_brand_lalithaajewellery_.jpg',
  thangamayil: 'lookups/avatars/_brand_thangamayiljewellery.jpg',
  // Site icons read from each brand's own homepage (served from ~/Desktop/rivalbrief/frontend/public/logos).
  giva: 'logos/giva.png',
  'the-amethyst-store': 'logos/the-amethyst-store.png',
  indriya: 'logos/indriya.png',
  gruns: 'logos/gruns.png',
};
export const logoFor = (s) => (LOGOS[s] ? `/${LOGOS[s]}` : null);

export const ADS_VIEWS = [['insights', 'Insights'], ['meta', 'Meta ads'], ['reels', 'Instagram reels']];
export const REG_VIEWS = [['strategy', 'Strategy'], ['meta', 'Meta ads'], ['creators', 'Creators'], ['google', 'Google & YouTube'], ['boosted', 'Boosted YouTube']];
