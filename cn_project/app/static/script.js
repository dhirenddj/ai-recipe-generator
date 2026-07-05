const dropZone = document.getElementById('dropZone');
const fileInput = document.getElementById('fileInput');
const previewContainer = document.getElementById('previewContainer');
const previewImage = document.getElementById('previewImage');
const removeImageBtn = document.getElementById('removeImage');
const loading = document.getElementById('loading');
const results = document.getElementById('results');
const ingredientsList = document.getElementById('ingredientsList');
const suggestionsList = document.getElementById('suggestionsList');
const recipeModal = document.getElementById('recipeModal');
const recipeContent = document.getElementById('recipeContent');
const closeModal = document.querySelector('.close');

let currentFile = null;

// Click to browse
dropZone.addEventListener('click', (e) => {
    if (e.target !== removeImageBtn && !previewContainer.contains(e.target)) {
        fileInput.click();
    }
});

// File input change
fileInput.addEventListener('change', (e) => {
    if (e.target.files.length > 0) {
        handleFile(e.target.files[0]);
    }
});

// Drag and drop events
dropZone.addEventListener('dragover', (e) => {
    e.preventDefault();
    dropZone.classList.add('drag-over');
});

dropZone.addEventListener('dragleave', () => {
    dropZone.classList.remove('drag-over');
});

dropZone.addEventListener('drop', (e) => {
    e.preventDefault();
    dropZone.classList.remove('drag-over');
    
    const files = e.dataTransfer.files;
    if (files.length > 0) {
        const file = files[0];
        if (file.type.startsWith('image/')) {
            handleFile(file);
        } else {
            alert('Please drop an image file');
        }
    }
});

// Handle file selection
function handleFile(file) {
    currentFile = file;
    
    // Show preview
    const reader = new FileReader();
    reader.onload = (e) => {
        previewImage.src = e.target.result;
        previewContainer.style.display = 'block';
        document.querySelector('.drop-content').style.display = 'none';
        
        // Analyze image
        analyzeImage(file);
    };
    reader.readAsDataURL(file);
}

// Remove image
removeImageBtn.addEventListener('click', (e) => {
    e.stopPropagation();
    currentFile = null;
    previewContainer.style.display = 'none';
    document.querySelector('.drop-content').style.display = 'block';
    results.style.display = 'none';
    fileInput.value = '';
});

// Analyze image
async function analyzeImage(file) {
    loading.style.display = 'block';
    results.style.display = 'none';
    
    const formData = new FormData();
    formData.append('file', file);
    
    try {
        const response = await fetch('/api/analyze-image', {
            method: 'POST',
            body: formData
        });
        
        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }
        
        const data = await response.json();
        displayResults(data);
    } catch (error) {
        console.error('Error analyzing image:', error);
        alert('Error analyzing image. Please try again.');
    } finally {
        loading.style.display = 'none';
    }
}

// Display results
function displayResults(data) {
    // Display ingredients
    ingredientsList.innerHTML = '';
    data.detected_ingredients.forEach(ingredient => {
        const tag = document.createElement('div');
        tag.className = 'ingredient-tag';
        tag.innerHTML = `
            <span>${ingredient.name}</span>
            <span class="confidence-badge">${(ingredient.confidence * 100).toFixed(0)}%</span>
        `;
        ingredientsList.appendChild(tag);
    });
    
    // Display suggestions
    suggestionsList.innerHTML = '';
    data.suggestions.forEach(suggestion => {
        const card = document.createElement('div');
        card.className = 'dish-card';
        card.innerHTML = `
            <div class="dish-name">${suggestion.name}</div>
            <div class="score-bar">
                <div class="score-fill" style="width: ${suggestion.feasibility_score * 100}%"></div>
            </div>
            <div style="font-size: 0.9em; color: #666; margin: 5px 0;">
                ${(suggestion.feasibility_score * 100).toFixed(0)}% match
            </div>
            <div class="reasoning">${suggestion.reasoning}</div>
            ${suggestion.missing_ingredients.length > 0 ? 
                `<div class="missing-ingredients">Missing: ${suggestion.missing_ingredients.join(', ')}</div>` : 
                ''
            }
            <div class="dish-actions">
                <button class="view-recipe-btn" onclick="getRecipe('${suggestion.name}')">
                    View Recipe
                </button>
                <button class="view-video-btn" onclick="getRecipeVideo('${suggestion.name}')">
                    Generate Video
                </button>
            </div>
        `;
        suggestionsList.appendChild(card);
    });
    
    results.style.display = 'block';
}

// Get recipe
async function getRecipe(dishName) {
    try {
        const response = await fetch(`/api/recipe/${encodeURIComponent(dishName)}`);
        
        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }
        
        const recipe = await response.json();
        displayRecipe(recipe);
    } catch (error) {
        console.error('Error fetching recipe:', error);
        alert('Error fetching recipe. Please try again.');
    }
}

// Get recipe video
async function getRecipeVideo(dishName) {
    try {
        const response = await fetch(`/api/recipe-video/${encodeURIComponent(dishName)}`);

        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }

        const videoInfo = await response.json();
        displayVideoInfo(videoInfo);

        // If it's still running, poll for completion.
        if (videoInfo && videoInfo.job_id && videoInfo.status && !videoInfo.video_url) {
            pollVideoStatus(videoInfo.job_id);
        }
    } catch (error) {
        console.error('Error fetching recipe video:', error);
        alert('Error generating video. Please try again.');
    }
}

// Display recipe in modal
function displayRecipe(recipe) {
    recipeContent.innerHTML = `
        <h2>${recipe.dish}</h2>
        
        <div class="recipe-section">
            <h3>Ingredients</h3>
            <ul class="recipe-ingredients">
                ${recipe.ingredients.map(ing => `<li>${ing}</li>`).join('')}
            </ul>
        </div>
        
        <div class="recipe-section">
            <h3>Instructions</h3>
            <ol class="recipe-steps">
                ${recipe.steps.map(step => `<li>${step}</li>`).join('')}
            </ol>
        </div>
        
        ${recipe.notes ? `<div class="recipe-notes"><strong>Note:</strong> ${recipe.notes}</div>` : ''}
    `;
    
    recipeModal.style.display = 'block';
}

// Display video info in modal
function displayVideoInfo(videoInfo) {
    const videoUrl = videoInfo.video_url;
    const prompt = videoInfo.prompt;
    const status = videoInfo.status || 'unknown';
    const jobId = videoInfo.job_id || '';

    recipeContent.innerHTML = `
        <h2>${videoInfo.dish} - Cooking Video</h2>

        <div class="recipe-section">
            <h3>Video</h3>
            <div class="video-status">
                <p><strong>Status:</strong> <span id="videoStatusText">${status}</span></p>
                ${jobId ? `<p><strong>Job ID:</strong> <span class="mono">${jobId}</span></p>` : ``}
                ${jobId ? `<button class="refresh-video-btn" onclick="refreshVideoStatus('${jobId}')">Refresh status</button>` : ``}
            </div>
            ${videoUrl ? `
                <div class="video-box">
                    <p><strong>Video link:</strong> <a href="${videoUrl}" target="_blank" rel="noopener noreferrer">${videoUrl}</a></p>
                    ${status === 'mock' ? `<p class="video-note">This is a placeholder URL until you connect a real AI video provider.</p>` : ``}
                </div>
            ` : `
                <p id="videoPendingText">No video URL yet. If status is “starting/processing”, it may take a bit—use Refresh.</p>
            `}
        </div>

        <div class="recipe-section">
            <h3>Prompt sent to video model</h3>
            <pre class="video-prompt">${escapeHtml(prompt || '')}</pre>
        </div>
    `;

    recipeModal.style.display = 'block';
}

async function refreshVideoStatus(jobId) {
    try {
        const response = await fetch(`/api/recipe-video/status/${encodeURIComponent(jobId)}`);
        if (!response.ok) throw new Error(`HTTP error! status: ${response.status}`);
        const statusInfo = await response.json();

        const statusEl = document.getElementById('videoStatusText');
        if (statusEl && statusInfo.status) statusEl.textContent = statusInfo.status;

        // If we got a URL, re-render the modal with it (keep prompt if present).
        if (statusInfo.video_url) {
            displayVideoInfo({
                dish: 'Video',
                prompt: (document.querySelector('.video-prompt')?.textContent) || '',
                video_url: statusInfo.video_url,
                job_id: jobId,
                status: statusInfo.status
            });
        }
    } catch (e) {
        console.error('Error refreshing video status:', e);
        alert('Failed to refresh status.');
    }
}

function pollVideoStatus(jobId) {
    // Light polling loop for UX; stops when succeeded/failed.
    const maxAttempts = 30;
    let attempts = 0;

    const tick = async () => {
        attempts += 1;
        try {
            const response = await fetch(`/api/recipe-video/status/${encodeURIComponent(jobId)}`);
            if (!response.ok) return;
            const statusInfo = await response.json();

            const statusEl = document.getElementById('videoStatusText');
            if (statusEl && statusInfo.status) statusEl.textContent = statusInfo.status;

            if (statusInfo.video_url || ['succeeded', 'failed', 'canceled'].includes(statusInfo.status)) {
                if (statusInfo.video_url) {
                    displayVideoInfo({
                        dish: 'Video',
                        prompt: (document.querySelector('.video-prompt')?.textContent) || '',
                        video_url: statusInfo.video_url,
                        job_id: jobId,
                        status: statusInfo.status
                    });
                }
                return;
            }
        } catch (_) {
            // ignore transient polling failures
        }

        if (attempts < maxAttempts) {
            setTimeout(tick, 2500);
        }
    };

    setTimeout(tick, 2500);
}

function escapeHtml(unsafe) {
    return unsafe
        .replaceAll('&', '&amp;')
        .replaceAll('<', '&lt;')
        .replaceAll('>', '&gt;')
        .replaceAll('"', '&quot;')
        .replaceAll("'", '&#039;');
}

// Close modal
closeModal.addEventListener('click', () => {
    recipeModal.style.display = 'none';
});

window.addEventListener('click', (e) => {
    if (e.target === recipeModal) {
        recipeModal.style.display = 'none';
    }
});

// Prevent default drag behavior on window
window.addEventListener('dragover', (e) => {
    e.preventDefault();
});

window.addEventListener('drop', (e) => {
    e.preventDefault();
});
