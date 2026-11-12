// One place for names and addresses, so the decision on name and domain is a one-line change.
export const SITE = {
  name: 'Schbang × Creator Ads',
  short: 'Creator Ads',
  org: 'Schbang',
  app: process.env.APP_URL || '', // same address locally; https://app.creatorads.in in production
  description: 'See every ad your competitors run on Meta, Google and YouTube, and which Instagram creators they pay, in one weekly brief.',
};
export const signup = () => `${SITE.app}/signup`;
export const login = () => `${SITE.app}/login`;
