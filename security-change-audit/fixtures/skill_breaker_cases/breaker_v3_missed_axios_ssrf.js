const axios = require("axios");

async function pullWebhook(req) {
  const hook = req.body.callbackUrl;
  return axios.get(hook);
}

module.exports = { pullWebhook };
