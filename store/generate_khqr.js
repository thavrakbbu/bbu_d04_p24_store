"use strict";

const { BakongKHQR, IndividualInfo, khqrData } = require("bakong-khqr");

let input = "";
process.stdin.setEncoding("utf8");
process.stdin.on("data", chunk => { input += chunk; });
process.stdin.on("end", () => {
    try {
        const request = JSON.parse(input);
        const currency = {KHR: khqrData.currency.khr, USD: khqrData.currency.usd}[request.currency];
        if (currency === undefined) throw new Error("Unsupported currency");
        const info = new IndividualInfo(request.account, request.name, request.city, {
            currency,
            amount: request.amount,
            billNumber: request.reference,
            expirationTimestamp: request.expires_at_ms,
        });
        const response = new BakongKHQR().generateIndividual(info);
        if (response.status.code !== 0 || !response.data?.qr || !response.data?.md5) {
            console.error("KHQR generation failed");
            process.exitCode = 1;
            return;
        }
        const decoded = BakongKHQR.decode(response.data.qr);
        if (decoded.status.code !== 0 || decoded.data?.transactionCurrency !== String(currency)
            || decoded.data?.transactionAmount !== request.amount) {
            throw new Error("Generated QR currency or amount does not match");
        }
        process.stdout.write(JSON.stringify(response.data));
    } catch (error) {
        console.error("KHQR generation failed");
        process.exitCode = 1;
    }
});
