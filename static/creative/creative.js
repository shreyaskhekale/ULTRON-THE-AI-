
// ============================================================
// ULTRON CREATIVE STUDIO
// AI IMAGE GENERATOR - FRONTEND
// QWEN PROMPT ENHANCEMENT + CLOUDFLARE FLUX
// ============================================================


// ============================================================
// 1. HTML ELEMENTS
// ============================================================

const promptInput = document.getElementById("prompt");

const generateButton = document.getElementById("generateButton");
const buttonText = document.getElementById("buttonText");

const messageBox = document.getElementById("message");
const characterCount = document.getElementById("characterCount");

const emptyState = document.getElementById("emptyState");
const imageResult = document.getElementById("imageResult");

const generatedImage = document.getElementById("generatedImage");
const imageName = document.getElementById("imageName");
const downloadButton = document.getElementById("downloadButton");

const historyGrid = document.getElementById("historyGrid");

const enhancedPromptBox =
    document.getElementById("enhancedPromptBox");

const enhancedPromptText =
    document.getElementById("enhancedPromptText");


// ============================================================
// 2. PROMPT CHARACTER COUNTER
// ============================================================

promptInput.addEventListener("input", () => {

    characterCount.textContent =
        `${promptInput.value.length} / 2000`;

});


// ============================================================
// 3. MESSAGE DISPLAY
// ============================================================

function showMessage(message, isError = false) {

    messageBox.textContent = message;

    messageBox.style.color = isError
        ? "#f87171"
        : "#7dd3fc";

}


// ============================================================
// 4. GENERATE AI IMAGE
// ============================================================

async function generateImage() {

    const prompt = promptInput.value.trim();

    // Validate prompt
    if (!prompt) {

        showMessage(
            "Please enter an image description first.",
            true
        );

        promptInput.focus();

        return;
    }

    if (prompt.length > 2000) {

        showMessage(
            "Your prompt exceeds the 2000-character limit.",
            true
        );

        return;
    }


    // Prepare interface
    generateButton.disabled = true;

    buttonText.textContent = "Understanding your prompt...";

    showMessage(
        "ULTRON is understanding your idea using Qwen AI."
    );

    enhancedPromptBox.classList.add("hidden");


    try {

        // ----------------------------------------------------
        // STEP 1: Send prompt to ULTRON backend
        // Qwen enhances it, then FLUX generates the image.
        // ----------------------------------------------------

        const response = await fetch(
            "/api/creative/generate-image",
            {
                method: "POST",

                headers: {
                    "Content-Type": "application/json"
                },

                body: JSON.stringify({
                    prompt: prompt
                })
            }
        );


        // ----------------------------------------------------
        // STEP 2: Read server response
        // ----------------------------------------------------

        const data = await response.json();

        if (!response.ok) {

            throw new Error(
                data.detail || "Image generation failed."
            );

        }


        if (!data.success || !data.image_url) {

            throw new Error(
                "ULTRON returned an invalid image-generation result."
            );

        }


        // ----------------------------------------------------
        // STEP 3: Display Qwen-enhanced prompt
        // ----------------------------------------------------

        enhancedPromptText.textContent =
            data.enhanced_prompt ||
            "No enhanced prompt was returned.";

        enhancedPromptBox.classList.remove("hidden");


        // ----------------------------------------------------
        // STEP 4: Display generated image
        // ----------------------------------------------------

        const imageUrl =
            data.image_url + "?t=" + Date.now();

        generatedImage.src = imageUrl;

        imageName.textContent = data.filename;

        downloadButton.href = data.image_url;

        downloadButton.download = data.filename;


        // Show image result
        emptyState.classList.add("hidden");

        imageResult.classList.remove("hidden");


        // ----------------------------------------------------
        // STEP 5: Show success message
        // ----------------------------------------------------

        showMessage(
            "Your image has been generated successfully!"
        );


        // ----------------------------------------------------
        // STEP 6: Refresh creation history
        // ----------------------------------------------------

        await loadHistory();

    }


    catch (error) {

        console.error(
            "ULTRON Image Generation Error:",
            error
        );

        showMessage(
            error.message || "Something went wrong.",
            true
        );

    }


    finally {

        generateButton.disabled = false;

        buttonText.textContent = "✦ Generate Image";

    }

}


// ============================================================
// 5. LOAD IMAGE CREATION HISTORY
// ============================================================

async function loadHistory() {

    historyGrid.innerHTML =
        '<p class="history-empty">Loading your creations...</p>';


    try {

        const response = await fetch(
            "/api/creative/images"
        );


        const data = await response.json();


        if (!response.ok) {

            throw new Error(
                data.detail || "Could not load image history."
            );

        }


        historyGrid.innerHTML = "";


        // No previous images
        if (
            !data.images ||
            data.images.length === 0
        ) {

            historyGrid.innerHTML =
                '<p class="history-empty">No images generated yet.</p>';

            return;

        }


        // Display every generated image
        data.images.forEach((item) => {

            const card = document.createElement("div");

            card.className = "history-card";


            const img = document.createElement("img");

            img.src = item.image_url;

            img.alt = "ULTRON generated image";

            img.loading = "lazy";


            // Open image from history
            img.addEventListener("click", () => {

                displayPreviousImage(item);

            });


            const name = document.createElement("p");

            name.textContent = item.filename;


            card.appendChild(img);

            card.appendChild(name);

            historyGrid.appendChild(card);

        });

    }


    catch (error) {

        console.error(
            "ULTRON History Error:",
            error
        );

        historyGrid.innerHTML = "";

        const errorText = document.createElement("p");

        errorText.className = "history-empty";

        errorText.textContent = error.message;

        historyGrid.appendChild(errorText);

    }

}


// ============================================================
// 6. DISPLAY PREVIOUSLY GENERATED IMAGE
// ============================================================

function displayPreviousImage(item) {

    const imageUrl =
        item.image_url + "?t=" + Date.now();


    generatedImage.src = imageUrl;

    imageName.textContent = item.filename;

    downloadButton.href = item.image_url;

    downloadButton.download = item.filename;


    emptyState.classList.add("hidden");

    imageResult.classList.remove("hidden");


    // Previous image may not have its original enhanced prompt
    enhancedPromptBox.classList.add("hidden");


    showMessage(
        "Displaying an image from your creation history."
    );


    // Scroll to the image preview
    document.querySelector(".generator").scrollIntoView({
        behavior: "smooth",
        block: "start"
    });

}


// ============================================================
// 7. DOWNLOAD IMAGE
// ============================================================

downloadButton.addEventListener("click", (event) => {

    if (!downloadButton.href ||
        downloadButton.getAttribute("href") === "#") {

        event.preventDefault();

        showMessage(
            "Please generate or select an image first.",
            true
        );

    }

});


// ============================================================
// 8. INITIALIZE CREATIVE STUDIO
// ============================================================

document.addEventListener("DOMContentLoaded", () => {

    characterCount.textContent =
        `${promptInput.value.length} / 2000`;

    enhancedPromptBox.classList.add("hidden");

    loadHistory();

});


// ============================================================
// END OF ULTRON CREATIVE STUDIO JAVASCRIPT
// ============================================================
