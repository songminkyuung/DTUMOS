module.exports = function override(config) {
  // Fix ESM fullySpecified resolution for @flowmap.gl packages
  config.module.rules.push({
    test: /\.m?js$/,
    resolve: {
      fullySpecified: false,
    },
  });
  return config;
};
