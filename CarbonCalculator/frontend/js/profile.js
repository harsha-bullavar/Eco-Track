const API_URL = '';

document.addEventListener('DOMContentLoaded', () => {
    loadUserProfile();
    setupImageUpload();
    loadProfileStats();
});

function loadUserProfile() {
    const raw = sessionStorage.getItem('user');
    if (raw) {
        const user = JSON.parse(raw);
        // Update profile details
        document.getElementById('user-name').textContent = user.name || 'Not set';
        document.getElementById('user-email').textContent = user.email || 'Not set';
        document.getElementById('user-location').textContent = user.location || 'Not set';
        document.getElementById('user-joined').textContent = user.joined || 'Not available';
        
        // Load profile image if exists
        if (user.profileImage) {
            document.getElementById('profile-image').src = user.profileImage;
        }
    } else {
        // If no user in session, keep the page visible but use placeholders
        console.warn('No user found in sessionStorage; showing placeholders.');
    }
}

function setupImageUpload() {
    const imageInput = document.getElementById('image-upload');
    if (!imageInput) return;
    imageInput.addEventListener('change', async (e) => {
        const file = e.target.files[0];
        if (file) {
            const reader = new FileReader();
            reader.onload = function(e) {
                document.getElementById('profile-image').src = e.target.result;
                // Save to session storage
                const user = JSON.parse(sessionStorage.getItem('user') || '{}');
                user.profileImage = e.target.result;
                sessionStorage.setItem('user', JSON.stringify(user));
            };
            reader.readAsDataURL(file);
        }
    });
}

async function loadProfileStats() {
    try {
        const [statsResponse, historyResponse] = await Promise.all([
            fetch(`${API_URL}/api/stats`, { credentials: 'include' }),
            fetch(`${API_URL}/api/history`, { credentials: 'include' })
        ]);
        if (!statsResponse.ok || !historyResponse.ok) {
            throw new Error('Could not load authenticated footprint estimates.');
        }

        const stats = await statsResponse.json();
        const history = await historyResponse.json();
        const latestEstimate = document.getElementById('latest-estimate');
        const calculationCount = document.getElementById('total-calculations');
        const activityEmissions = document.getElementById('activity-emissions');
        const calculationBasis = document.getElementById('calculation-basis');

        latestEstimate.textContent = Number.isFinite(stats.current_score)
            ? `${stats.current_score.toFixed(2)} t CO₂e/year`
            : 'Unavailable';
        calculationCount.textContent = Array.isArray(history)
            ? history.length.toString()
            : '0';
        activityEmissions.textContent = stats.activity_emissions_available
            ? 'Available'
            : 'Not logged';
        calculationBasis.textContent = stats.basis === 'legacy_annualized_estimate'
            ? 'Legacy annualized estimates'
            : 'Unavailable';

    } catch (error) {
        console.error('Error loading profile stats:', error);
        document.getElementById('latest-estimate').textContent = 'Unavailable';
        document.getElementById('total-calculations').textContent = '0';
        document.getElementById('activity-emissions').textContent = 'Not logged';
        document.getElementById('calculation-basis').textContent = 'Unavailable';
    }
}

// Initialize a default user in sessionStorage only if missing
if (!sessionStorage.getItem('user')) {
    const userData = {
        name: "User's Name",
        email: "user@example.com",
        location: "City, Country",
        joined: "November 2025",
        profileImage: null // Will be set when user uploads an image
    };
    sessionStorage.setItem('user', JSON.stringify(userData));
}