export default {
  multipass: false,
  plugins: [
    {
      name: "preset-default",
      params: {
        overrides: {
          cleanupIds: false,
          removeViewBox: false
        }
      }
    }
  ]
};
