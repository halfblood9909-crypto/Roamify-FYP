export default {
  images: { qualities: [75, 90], deviceSizes: [640, 750, 828, 1080, 1200, 1600, 1920, 2400, 2880, 3840] },
  experimental: { proxyTimeout: 280000 },
  async rewrites() {
    return [{ source: '/api/:path*', destination: `${process.env.API_BASE_URL || 'http://127.0.0.1:8000'}/api/:path*` }];
  },
};
