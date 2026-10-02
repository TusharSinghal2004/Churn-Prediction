const fileInput = document.getElementById('csv-file');
const dropZone = document.getElementById('drop-zone');
const fileNameDisplay = document.getElementById('file-name');
const trainBtn = document.getElementById('train-btn');
const loadingIndicator = document.getElementById('loading');
const resultsSection = document.getElementById('results-section');
const resultsBody = document.getElementById('results-body');
const totalScanned = document.getElementById('total-scanned');

let selectedFile = null;

const requiredFields = [
    { key: 'customer_id', label: 'Customer ID (Required)' },
    { key: 'order_date', label: 'Order Date (Required)' },
    { key: 'order_value', label: 'Order Value / Amount (Required)' },
    { key: 'discount_used', label: 'Discount Used (Optional)' },
    { key: 'product_category', label: 'Product Category (Optional)' },
    { key: 'signup_date', label: 'Signup Date (Optional)' },
    { key: 'channel', label: 'Acquisition Channel (Optional)' }
];

async function fetchColumns(file) {
    const formData = new FormData();
    formData.append('file', file);
    try {
        const response = await fetch('/get-columns', { method: 'POST', body: formData });
        if (!response.ok) throw new Error("Could not parse CSV headers");
        const data = await response.json();
        showMappingUI(data.columns);
    } catch (e) {
        alert(e.message);
    }
}

function showMappingUI(columns) {
    const container = document.getElementById('mapping-container');
    container.innerHTML = '';
    
    const options = `<option value="">-- Ignore / Not Present --</option>` + 
        columns.map(c => `<option value="${c}">${c}</option>`).join('');

    requiredFields.forEach(field => {
        const div = document.createElement('div');
        div.style.display = 'flex';
        div.style.justifyContent = 'space-between';
        div.style.alignItems = 'center';
        
        div.innerHTML = `
            <label style="font-weight: 500; color: var(--text-secondary);">${field.label}</label>
            <select class="column-select" data-key="${field.key}" style="padding: 0.5rem; border-radius: 6px; border: 1px solid var(--border-color); width: 50%; font-family: inherit;">
                ${options}
            </select>
        `;
        container.appendChild(div);
    });
    
    document.getElementById('mapping-section').classList.remove('hidden');
    trainBtn.classList.remove('hidden');
    trainBtn.disabled = false;
}

// Handle file selection
fileInput.addEventListener('change', (e) => {
    if (e.target.files.length > 0) {
        selectedFile = e.target.files[0];
        fileNameDisplay.textContent = selectedFile.name;
        fetchColumns(selectedFile);
    }
});

// Drag and drop events
dropZone.addEventListener('dragover', (e) => {
    e.preventDefault();
    dropZone.classList.add('dragover');
});

dropZone.addEventListener('dragleave', () => {
    dropZone.classList.remove('dragover');
});

dropZone.addEventListener('drop', (e) => {
    e.preventDefault();
    dropZone.classList.remove('dragover');
    if (e.dataTransfer.files.length > 0) {
        selectedFile = e.dataTransfer.files[0];
        if (selectedFile.name.endsWith('.csv')) {
            fileInput.files = e.dataTransfer.files;
            fileNameDisplay.textContent = selectedFile.name;
            fetchColumns(selectedFile);
        } else {
            alert('Please upload a valid CSV file.');
        }
    }
});

// Map SHAP features to actionable recommendations
const recommendationMap = {
    'recency': "Customer hasn't bought recently. Send a personalized 'We miss you' offer.",
    'freq_90d': "Recent activity is dropping. Offer a time-limited discount to drive immediate purchase.",
    'freq_180d': "Medium-term engagement is weak. Enroll in a nurture email sequence.",
    'freq_365d': "Long-term engagement is low. Re-evaluate product fit for this customer.",
    'total_spend': "High value at risk. Provide a VIP loyalty reward or dedicated support outreach.",
    'aov': "Average order value dropping. Suggest bundled products or volume discounts.",
    'spend_trend': "Spend is trending downwards. Request feedback to identify dissatisfaction.",
    'interval_var': "Purchase frequency is highly erratic. Encourage subscription or auto-replenish.",
    'discount_dependency_ratio': "Highly dependent on discounts. Trigger a personalized promotion.",
    'category_diversity': "Low category diversity. Cross-sell complementary product categories.",
    'tenure': "Tenure effect. Highlight new features or products they haven't tried yet.",
    'recency_vs_avg_interval': "Missed their usual purchase cycle. Send an automated reminder.",
    'channel_organic': "Organic acquisition. Leverage SEO content or community forums.",
    'channel_paid_search': "Paid acquisition. Retarget with customized display ads.",
    'channel_email': "Email-driven. Increase email touchpoints with educational content.",
    'channel_social': "Social acquisition. Engage on social media platforms with influencer content.",
    'channel_referral': "Referral acquisition. Offer incentives for referring another friend."
};

function getRecommendation(feature) {
    // Exact match
    if (recommendationMap[feature]) {
        return recommendationMap[feature];
    }
    // Partial match for one-hot encoded features
    for (const key in recommendationMap) {
        if (feature.startsWith(key)) {
            return recommendationMap[key];
        }
    }
    return `Review ${feature.replace(/_/g, ' ')} for potential retention improvements.`;
}

function getRiskColor(tier) {
    if (tier === 'high') return 'var(--high-risk)';
    if (tier === 'medium') return 'var(--medium-risk)';
    return 'var(--low-risk)';
}

trainBtn.addEventListener('click', async () => {
    if (!selectedFile) return;

    const mapping = {};
    document.querySelectorAll('.column-select').forEach(select => {
        mapping[select.dataset.key] = select.value;
    });

    if (!mapping.customer_id || !mapping.order_date || !mapping.order_value) {
        alert("Please map Customer ID, Order Date, and Order Value before continuing!");
        return;
    }

    const formData = new FormData();
    formData.append('file', selectedFile);
    formData.append('mapping', JSON.stringify(mapping));

    // UI Updates
    trainBtn.classList.add('hidden');
    document.getElementById('mapping-section').classList.add('hidden');
    loadingIndicator.classList.remove('hidden');
    resultsSection.classList.add('hidden');

    try {
        const response = await fetch('/map-and-train', {
            method: 'POST',
            body: formData
        });

        if (!response.ok) {
            const errorData = await response.json().catch(() => null);
            throw new Error(errorData?.detail || `Server Error: ${response.status}`);
        }

        const data = await response.json();
        displayResults(data.predictions);
    } catch (error) {
        alert(error.message);
    } finally {
        trainBtn.classList.remove('hidden');
        loadingIndicator.classList.add('hidden');
    }
});

function displayResults(predictions) {
    resultsBody.innerHTML = '';
    totalScanned.textContent = predictions.length;

    predictions.forEach(pred => {
        const tr = document.createElement('tr');
        
        const probPct = (pred.churn_probability * 100).toFixed(1);
        const color = getRiskColor(pred.risk_tier);
        
        let recommendationsHtml = '<ul class="recommendation-list">';
        pred.top_3_shap_features.forEach(feat => {
            recommendationsHtml += `<li><strong>${feat}:</strong> ${getRecommendation(feat)}</li>`;
        });
        recommendationsHtml += '</ul>';

        tr.innerHTML = `
            <td><strong>#${pred.customer_id}</strong></td>
            <td>
                <div style="font-weight: 600;">${probPct}%</div>
                <div class="prob-bar-container">
                    <div class="prob-bar" style="width: ${probPct}%; background-color: ${color};"></div>
                </div>
            </td>
            <td><span class="risk-badge risk-${pred.risk_tier}">${pred.risk_tier} Risk</span></td>
            <td>${recommendationsHtml}</td>
        `;
        resultsBody.appendChild(tr);
    });

    resultsSection.classList.remove('hidden');
    // Scroll to results
    resultsSection.scrollIntoView({ behavior: 'smooth' });
}
