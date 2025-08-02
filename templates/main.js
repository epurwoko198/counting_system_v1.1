
/**
 * Main JavaScript for Velodrome Detection System
 */

// DOM Ready
document.addEventListener('DOMContentLoaded', function() {
    // Initialize tooltips
    initTooltips();
    
    // Initialize charts if they exist
    initCharts();
    
    // Setup camera controls
    setupCameraControls();
    
    // Setup auto-refresh
    setupAutoRefresh();
    
    // Setup form validation
    setupFormValidation();
    
    // Setup modal handlers
    setupModalHandlers();
    
    // Setup dark mode toggle
    setupDarkMode();
    
    console.log('Velodrome Detection System initialized');
});

/**
 * Initialize Bootstrap tooltips
 */
function initTooltips() {
    const tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
    tooltipTriggerList.map(function (tooltipTriggerEl) {
        return new bootstrap.Tooltip(tooltipTriggerEl);
    });
}

/**
 * Initialize charts if they exist on the page
 */
function initCharts() {
    // This is a placeholder - actual chart initialization is done in the specific page templates
    console.log('Charts initialized if present');
}

/**
 * Setup camera controls
 */
function setupCameraControls() {
    // Camera control buttons
    document.querySelectorAll('.camera-control').forEach(button => {
        button.addEventListener('click', function() {
            const camera = this.dataset.camera;
            const action = this.dataset.action;
            
            // Show loading state
            this.disabled = true;
            const originalText = this.innerHTML;
            this.innerHTML = '<span class="spinner-border spinner-border-sm" role="status" aria-hidden="true"></span> Loading...';
            
            // Send control request
            fetch(`/api/camera/${camera}/control`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({ action })
            })
            .then(response => response.json())
            .then(data => {
                // Reset button state
                this.disabled = false;
                this.innerHTML = originalText;
                
                if (data.success) {
                    // Update camera status
                    updateCameraStatus(camera);
                    
                    // Show success toast
                    showToast(`Camera ${camera} ${action} successful`, 'success');
                } else {
                    // Show error toast
                    showToast(`Failed to ${action} camera: ${data.error}`, 'danger');
                }
            })
            .catch(error => {
                // Reset button state
                this.disabled = false;
                this.innerHTML = originalText;
                
                // Show error toast
                showToast(`Error: ${error.message}`, 'danger');
                console.error('Error:', error);
            });
        });
    });
}

/**
 * Update camera status
 * @param {string} camera - Camera ID
 */
function updateCameraStatus(camera) {
    fetch(`/api/camera/${camera}/status`)
        .then(response => response.json())
        .then(data => {
            const statusElement = document.querySelector(`.camera-status[data-camera="${camera}"]`);
            if (statusElement) {
                if (data.status === 'running') {
                    if (data.paused) {
                        statusElement.innerHTML = '<span class="badge bg-warning">Paused</span>';
                    } else {
                        statusElement.innerHTML = '<span class="badge bg-success">Online</span>';
                    }
                } else {
                    statusElement.innerHTML = '<span class="badge bg-danger">Offline</span>';
                }
            }
        })
        .catch(error => {
            console.error('Error:', error);
        });
}

/**
 * Update all camera statuses
 */
function updateAllCameraStatuses() {
    document.querySelectorAll('.camera-status').forEach(element => {
        const camera = element.dataset.camera;
        updateCameraStatus(camera);
    });
}

/**
 * Setup auto-refresh for dynamic content
 */
function setupAutoRefresh() {
    // Auto-refresh statistics every 30 seconds if on dashboard
    if (document.getElementById('refreshStats')) {
        setInterval(function() {
            if (document.getElementById('totalVehicles')) {
                updateStatistics();
            }
        }, 30000);
    }
    
    // Auto-refresh camera statuses every 30 seconds
    setInterval(function() {
        if (document.querySelector('.camera-status')) {
            updateAllCameraStatuses();
        }
    }, 30000);
}

/**
 * Update statistics on dashboard
 */
function updateStatistics() {
    fetch('/api/stats/current')
        .then(response => response.json())
        .then(data => {
            // Update totals
            if (document.getElementById('totalVehicles')) {
                document.getElementById('totalVehicles').textContent = data.totals.total_vehicles;
            }
            if (document.getElementById('totalPersons')) {
                document.getElementById('totalPersons').textContent = data.totals.total_persons;
            }
            if (document.getElementById('personsIn')) {
                document.getElementById('personsIn').textContent = data.totals.persons_in;
            }
            if (document.getElementById('personsOut')) {
                document.getElementById('personsOut').textContent = data.totals.persons_out;
            }
            
            // Update charts if they exist
            updateChartsWithData(data);
        })
        .catch(error => {
            console.error('Error updating statistics:', error);
        });
}

/**
 * Update charts with new data
 * @param {Object} data - Statistics data
 */
function updateChartsWithData(data) {
    // This is a placeholder - actual chart updates are done in the specific page templates
    console.log('Charts updated if present');
}

/**
 * Setup form validation
 */
function setupFormValidation() {
    // Password validation
    const passwordForms = document.querySelectorAll('form:has(input[type="password"])');
    passwordForms.forEach(form => {
        form.addEventListener('submit', function(event) {
            const newPassword = form.querySelector('input[name="new_password"]');
            const confirmPassword = form.querySelector('input[name="confirm_password"]');
            
            if (newPassword && confirmPassword) {
                if (newPassword.value !== confirmPassword.value) {
                    event.preventDefault();
                    showToast('New passwords do not match!', 'danger');
                }
                
                if (newPassword.value.length < 6) {
                    event.preventDefault();
                    showToast('Password must be at least 6 characters long!', 'danger');
                }
            }
        });
    });
}

/**
 * Setup modal handlers
 */
function setupModalHandlers() {
    // Edit user modal
    const editUserModal = document.getElementById('editUserModal');
    if (editUserModal) {
        editUserModal.addEventListener('show.bs.modal', function(event) {
            const button = event.relatedTarget;
            const userId = button.getAttribute('data-user-id');
            const username = button.getAttribute('data-username');
            const email = button.getAttribute('data-email');
            const role = button.getAttribute('data-role');
            
            document.getElementById('edit_user_id').value = userId;
            document.getElementById('edit_username').value = username;
            document.getElementById('edit_email').value = email;
            document.getElementById('edit_role').value = role;
            
            // Disable username field if it's the admin user
            if (username === 'admin') {
                document.getElementById('edit_username').disabled = true;
                document.getElementById('edit_role').disabled = true;
            } else {
                document.getElementById('edit_username').disabled = false;
                document.getElementById('edit_role').disabled = false;
            }
        });
    }
}

/**
 * Setup dark mode toggle
 */
function setupDarkMode() {
    const darkModeToggle = document.getElementById('darkModeToggle');
    if (darkModeToggle) {
        // Check for saved dark mode preference
        const darkMode = localStorage.getItem('darkMode') === 'true';
        
        // Set initial state
        if (darkMode) {
            document.body.classList.add('dark-mode');
            darkModeToggle.checked = true;
        }
        
        // Toggle dark mode
        darkModeToggle.addEventListener('change', function() {
            if (this.checked) {
                document.body.classList.add('dark-mode');
                localStorage.setItem('darkMode', 'true');
            } else {
                document.body.classList.remove('dark-mode');
                localStorage.setItem('darkMode', 'false');
            }
        });
    }
}

/**
 * Show toast notification
 * @param {string} message - Toast message
 * @param {string} type - Toast type (success, danger, warning, info)
 */
function showToast(message, type = 'info') {
    // Create toast container if it doesn't exist
    let toastContainer = document.querySelector('.toast-container');
    if (!toastContainer) {
        toastContainer = document.createElement('div');
        toastContainer.className = 'toast-container position-fixed bottom-0 end-0 p-3';
        document.body.appendChild(toastContainer);
    }
    
    // Create toast element
    const toastId = 'toast-' + Date.now();
    const toast = document.createElement('div');
    toast.className = `toast align-items-center text-white bg-${type} border-0`;
    toast.id = toastId;
    toast.setAttribute('role', 'alert');
    toast.setAttribute('aria-live', 'assertive');
    toast.setAttribute('aria-atomic', 'true');
    
    // Create toast content
    toast.innerHTML = `
        <div class="d-flex">
            <div class="toast-body">
                ${message}
            </div>
            <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast" aria-label="Close"></button>
        </div>
    `;
    
    // Add toast to container
    toastContainer.appendChild(toast);
    
    // Initialize and show toast
    const bsToast = new bootstrap.Toast(toast, {
        autohide: true,
        delay: 5000
    });
    bsToast.show();
    
    // Remove toast after it's hidden
    toast.addEventListener('hidden.bs.toast', function() {
        toast.remove();
    });
}

/**
 * Format date for display
 * @param {string} dateString - Date string
 * @returns {string} Formatted date
 */
function formatDate(dateString) {
    const date = new Date(dateString);
    return date.toLocaleDateString() + ' ' + date.toLocaleTimeString();
}

/**
 * Format number with commas
 * @param {number} number - Number to format
 * @returns {string} Formatted number
 */
function formatNumber(number) {
    return number.toString().replace(/\B(?=(\d{3})+(?!\d))/g, ",");
}
