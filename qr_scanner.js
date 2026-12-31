
let qrScanner = null;
let cameraRunning = false;

async function analyseQR(decodedText) {
    const resultBox = document.getElementById("scan-result");

    resultBox.textContent = "Analysing QR code...";

    try {
        const response = await fetch("/qr-scanner/analyse", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                qr_data: decodedText
            })
        });

        const data = await response.json();

        if (!response.ok || !data.success) {
            throw new Error(data.message || "Analysis failed.");
        }

        displayResult(data.analysis, decodedText);

    } catch (error) {
        console.error("Analysis error:", error);
        resultBox.textContent =
            "Unable to analyse QR code: " + error.message;
    }
}

// Display fraud analysis result
function displayResult(analysis, decodedText) {

    const resultBox = document.getElementById("scan-result");

    resultBox.innerHTML = "";

    const title = document.createElement("h5");
    title.textContent = "QR Fraud Analysis";

    const risk = document.createElement("h4");
    risk.textContent =
        "Risk Level: " + analysis.level;

    if (analysis.level === "HIGH") {
        risk.className = "text-danger";
    } else if (analysis.level === "MEDIUM") {
        risk.className = "text-warning";
    } else if (analysis.level === "LOW") {
        risk.className = "text-success";
    } else {
        risk.className = "text-secondary";
    }

    const score = document.createElement("p");
    score.textContent =
        "Risk Score: " + analysis.score + "/100";

    const reasonsHeading = document.createElement("h6");
    reasonsHeading.textContent = "Detection Details";

    const reasonsList = document.createElement("ul");

    analysis.reasons.forEach(reason => {
        const item = document.createElement("li");
        item.textContent = reason;
        reasonsList.appendChild(item);
    });

    const detailsHeading = document.createElement("h6");
    detailsHeading.textContent = "Extracted QR Information";

    const details = document.createElement("pre");
    details.style.whiteSpace = "pre-wrap";
    details.style.overflowWrap = "anywhere";
    details.textContent =
        JSON.stringify(analysis.details, null, 2);

    const warning = document.createElement("p");
    warning.className = "text-muted mt-3";
    warning.textContent =
        "Automated checks cannot guarantee that a QR code is safe. Verify the receiver independently before paying.";

    resultBox.appendChild(title);
    resultBox.appendChild(risk);
    resultBox.appendChild(score);
    resultBox.appendChild(reasonsHeading);
    resultBox.appendChild(reasonsList);
    resultBox.appendChild(detailsHeading);
    resultBox.appendChild(details);
    resultBox.appendChild(warning);
}

// Start camera scanner
async function startCamera() {

    if (cameraRunning) return;

    try {
        qrScanner = new Html5Qrcode("qr-reader");

        const cameras = await Html5Qrcode.getCameras();

        if (!cameras || cameras.length === 0) {
            throw new Error("No camera found.");
        }

        const selectedCamera =
            cameras.find(camera =>
                camera.label.toLowerCase().includes("back")
            ) || cameras[0];

        await qrScanner.start(
            selectedCamera.id,
            {
                fps: 10,
                qrbox: {
                    width: 250,
                    height: 250
                }
            },
            async (decodedText) => {

                await stopCamera();

                analyseQR(decodedText);
            },
            () => {}
        );

        cameraRunning = true;

    } catch (error) {

        console.error(error);

        document.getElementById("scan-result").textContent =
            "Camera could not start. Check camera permission.";

        qrScanner = null;
        cameraRunning = false;
    }
}

// Stop camera
async function stopCamera() {

    if (!qrScanner || !cameraRunning) return;

    try {
        await qrScanner.stop();
        await qrScanner.clear();

    } catch (error) {
        console.error("Camera stop error:", error);

    } finally {
        cameraRunning = false;
        qrScanner = null;
    }
}

// Scan uploaded QR image

async function scanUploadedImage() {

    const fileInput = document.getElementById("qr-image");
    const file = fileInput.files[0];

    const resultBox = document.getElementById("scan-result");

    if (!file) {
        resultBox.textContent =
            "Please select a QR code image first.";
        return;
    }

    if (!file.type.startsWith("image/")) {
        resultBox.textContent =
            "Please select a valid image.";
        return;
    }

    // Stop camera before scanning an uploaded image
    if (cameraRunning) {
        await stopCamera();
    }

    const temporaryScanner = new Html5Qrcode("qr-reader");

    try {

        resultBox.textContent = "Reading QR image...";

        const decodedText =
            await temporaryScanner.scanFile(file, true);

        await analyseQR(decodedText);

    } catch (error) {

        console.error("Image scanning error:", error);

        resultBox.textContent =
            "Could not read a QR code from this image. Try a clearer QR image.";

    } finally {

        // clear() is not a Promise in this library version
        try {
            temporaryScanner.clear();
        } catch (error) {
            console.log("Scanner cleanup:", error);
        }

    }
}


// Connect buttons
document.addEventListener("DOMContentLoaded", () => {

    document.getElementById("start-camera")
        .addEventListener("click", startCamera);

    document.getElementById("stop-camera")
        .addEventListener("click", stopCamera);

    document.getElementById("scan-image")
        .addEventListener("click", scanUploadedImage);

});
