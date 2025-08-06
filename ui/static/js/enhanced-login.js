/**
 * Enhanced Admin Login UX/UI Improvements
 * Provides progressive enhancement, better error handling, and user feedback
 */

class EnhancedLogin {
    constructor() {
        this.form = document.querySelector('form');
        this.submitButton = document.querySelector('button[type="submit"]');
        this.usernameField = document.querySelector('#username');
        this.passwordField = document.querySelector('#password');
        this.rememberField = document.querySelector('#remember');
        
        this.init();
    }

    init() {
        if (!this.form) return;

        this.setupProgressiveEnhancement();
        this.setupRealTimeValidation();
        this.setupFormSubmission();
        this.setupAccessibility();
        this.setupErrorRecovery();
        this.setupAnalytics();
    }

    setupProgressiveEnhancement() {
        // Add enhanced styling classes
        this.form.classList.add('enhanced-login');
        
        // Add loading overlay structure
        const overlay = document.createElement('div');
        overlay.className = 'login-loading-overlay d-none';
        overlay.innerHTML = `
            <div class="loading-spinner">
                <div class="spinner-border text-primary" role="status">
                    <span class="sr-only">Authenticating...</span>
                </div>
                <p class="mt-3 text-muted">Verifying credentials...</p>
            </div>
        `;
        this.form.parentNode.insertBefore(overlay, this.form.nextSibling);

        // Add password visibility toggle
        this.addPasswordToggle();
        
        // Add caps lock detection
        this.addCapsLockDetection();
        
        // Add enhanced error display
        this.addErrorDisplay();
    }

    addPasswordToggle() {
        if (!this.passwordField) return;

        const toggleButton = document.createElement('button');
        toggleButton.type = 'button';
        toggleButton.className = 'btn btn-outline-secondary password-toggle';
        toggleButton.innerHTML = '<i class="fas fa-eye"></i>';
        toggleButton.title = 'Show/hide password';
        toggleButton.setAttribute('aria-label', 'Toggle password visibility');

        // Wrap password field in input group
        const inputGroup = document.createElement('div');
        inputGroup.className = 'input-group';
        
        this.passwordField.parentNode.insertBefore(inputGroup, this.passwordField);
        inputGroup.appendChild(this.passwordField);
        inputGroup.appendChild(toggleButton);

        // Toggle functionality
        toggleButton.addEventListener('click', () => {
            const isPassword = this.passwordField.type === 'password';
            this.passwordField.type = isPassword ? 'text' : 'password';
            toggleButton.innerHTML = isPassword ? '<i class="fas fa-eye-slash"></i>' : '<i class="fas fa-eye"></i>';
            toggleButton.title = isPassword ? 'Hide password' : 'Show password';
        });
    }

    addCapsLockDetection() {
        if (!this.passwordField) return;

        const capsWarning = document.createElement('div');
        capsWarning.className = 'caps-lock-warning alert alert-warning d-none';
        capsWarning.innerHTML = '<i class="fas fa-exclamation-triangle"></i> Caps Lock is on';
        capsWarning.style.marginTop = '0.5rem';
        
        this.passwordField.parentNode.insertBefore(capsWarning, this.passwordField.nextSibling);

        this.passwordField.addEventListener('keypress', (e) => {
            const capsLockOn = e.getModifierState('CapsLock');
            capsWarning.classList.toggle('d-none', !capsLockOn);
        });
    }

    addErrorDisplay() {
        const errorContainer = document.createElement('div');
        errorContainer.className = 'login-error-container';
        errorContainer.innerHTML = `
            <div class="alert alert-danger login-error d-none" role="alert">
                <div class="d-flex">
                    <i class="fas fa-exclamation-circle me-2 mt-1"></i>
                    <div class="flex-grow-1">
                        <div class="error-title fw-bold"></div>
                        <div class="error-message"></div>
                        <div class="error-actions mt-2"></div>
                    </div>
                </div>
            </div>
        `;
        this.form.parentNode.insertBefore(errorContainer, this.form);
    }

    setupRealTimeValidation() {
        // Username validation
        if (this.usernameField) {
            this.usernameField.addEventListener('input', () => {
                this.validateUsername();
            });

            this.usernameField.addEventListener('blur', () => {
                this.validateUsername(true);
            });
        }

        // Password validation
        if (this.passwordField) {
            this.passwordField.addEventListener('input', () => {
                this.validatePassword();
            });

            this.passwordField.addEventListener('blur', () => {
                this.validatePassword(true);
            });
        }
    }

    validateUsername(showErrors = false) {
        const value = this.usernameField.value.trim();
        const isValid = value.length >= 2;

        this.updateFieldValidation(this.usernameField, isValid, 
            'Username must be at least 2 characters', showErrors);
        
        return isValid;
    }

    validatePassword(showErrors = false) {
        const value = this.passwordField.value;
        const isValid = value.length >= 6;

        this.updateFieldValidation(this.passwordField, isValid, 
            'Password must be at least 6 characters', showErrors);
        
        return isValid;
    }

    updateFieldValidation(field, isValid, errorMessage, showError) {
        const parentGroup = field.closest('.form-group');
        let feedback = parentGroup.querySelector('.invalid-feedback');

        if (!feedback) {
            feedback = document.createElement('div');
            feedback.className = 'invalid-feedback';
            parentGroup.appendChild(feedback);
        }

        field.classList.toggle('is-valid', isValid);
        field.classList.toggle('is-invalid', !isValid && showError);
        feedback.textContent = errorMessage;
    }

    setupFormSubmission() {
        this.form.addEventListener('submit', (e) => {
            e.preventDefault();
            this.handleSubmit();
        });

        // Keyboard shortcuts
        this.form.addEventListener('keydown', (e) => {
            // Ctrl+Enter to submit
            if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
                e.preventDefault();
                this.handleSubmit();
            }
            
            // Escape to clear form
            if (e.key === 'Escape') {
                this.clearForm();
            }
        });
    }

    async handleSubmit() {
        // Clear previous errors
        this.hideError();

        // Validate form
        const isUsernameValid = this.validateUsername(true);
        const isPasswordValid = this.validatePassword(true);

        if (!isUsernameValid || !isPasswordValid) {
            this.focusFirstError();
            return;
        }

        // Show loading state
        this.showLoading();

        try {
            // Prepare form data
            const formData = new FormData(this.form);
            
            // Submit with fetch API for better error handling
            const response = await fetch(this.form.action || '/admin/login', {
                method: 'POST',
                body: formData,
                credentials: 'same-origin',
                headers: {
                    'X-Requested-With': 'XMLHttpRequest'
                }
            });

            if (response.ok) {
                // Check if response is JSON (error) or redirect (success)
                const contentType = response.headers.get('content-type');
                
                if (contentType && contentType.includes('application/json')) {
                    const data = await response.json();
                    if (data.error) {
                        this.showError('Authentication Failed', data.error);
                    } else {
                        this.handleSuccess();
                    }
                } else {
                    // Successful redirect or HTML response
                    this.handleSuccess();
                }
            } else if (response.status === 429) {
                this.showError('Rate Limited', 
                    'Too many login attempts. Please wait before trying again.',
                    this.getRetryAction(response));
            } else if (response.status === 401) {
                this.showError('Invalid Credentials', 
                    'Please check your username and password.');
                this.focusUsernameField();
            } else {
                this.showError('Connection Error', 
                    'Unable to connect to the server. Please try again.');
            }

        } catch (error) {
            console.error('Login error:', error);
            this.showError('Network Error', 
                'Please check your internet connection and try again.');
        } finally {
            this.hideLoading();
        }
    }

    showLoading() {
        const overlay = document.querySelector('.login-loading-overlay');
        if (overlay) overlay.classList.remove('d-none');
        
        if (this.submitButton) {
            this.submitButton.disabled = true;
            this.submitButton.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Signing In...';
        }

        // Disable form fields
        [this.usernameField, this.passwordField].forEach(field => {
            if (field) field.disabled = true;
        });
    }

    hideLoading() {
        const overlay = document.querySelector('.login-loading-overlay');
        if (overlay) overlay.classList.add('d-none');
        
        if (this.submitButton) {
            this.submitButton.disabled = false;
            this.submitButton.innerHTML = '<i class="fas fa-sign-in-alt"></i> Sign In as Admin';
        }

        // Re-enable form fields
        [this.usernameField, this.passwordField].forEach(field => {
            if (field) field.disabled = false;
        });
    }

    handleSuccess() {
        // Show success message
        const successMsg = document.createElement('div');
        successMsg.className = 'alert alert-success';
        successMsg.innerHTML = `
            <i class="fas fa-check-circle"></i> Login successful! Redirecting to dashboard...
        `;
        this.form.parentNode.insertBefore(successMsg, this.form);

        // Redirect after a brief delay
        setTimeout(() => {
            window.location.href = '/admin/dashboard';
        }, 1500);
    }

    showError(title, message, actions = null) {
        const errorContainer = document.querySelector('.login-error');
        if (!errorContainer) return;

        const titleElement = errorContainer.querySelector('.error-title');
        const messageElement = errorContainer.querySelector('.error-message');
        const actionsElement = errorContainer.querySelector('.error-actions');

        titleElement.textContent = title;
        messageElement.textContent = message;
        
        if (actions) {
            actionsElement.innerHTML = actions;
        } else {
            actionsElement.innerHTML = '';
        }

        errorContainer.classList.remove('d-none');
        errorContainer.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }

    hideError() {
        const errorContainer = document.querySelector('.login-error');
        if (errorContainer) {
            errorContainer.classList.add('d-none');
        }
    }

    getRetryAction(response) {
        const retryAfter = response.headers.get('Retry-After');
        if (retryAfter) {
            const seconds = parseInt(retryAfter);
            const minutes = Math.ceil(seconds / 60);
            return `<small class="text-muted">Please try again in ${minutes} minute${minutes > 1 ? 's' : ''}.</small>`;
        }
        return '<small class="text-muted">Please try again in a few minutes.</small>';
    }

    setupAccessibility() {
        // Add ARIA live regions for dynamic feedback
        const liveRegion = document.createElement('div');
        liveRegion.setAttribute('aria-live', 'polite');
        liveRegion.setAttribute('aria-atomic', 'true');
        liveRegion.className = 'sr-only';
        liveRegion.id = 'login-status';
        document.body.appendChild(liveRegion);

        // Improve error announcements
        this.announceToScreenReader = (message) => {
            liveRegion.textContent = message;
            setTimeout(() => {
                liveRegion.textContent = '';
            }, 1000);
        };

        // Add keyboard navigation hints
        this.addKeyboardHints();
    }

    addKeyboardHints() {
        const hintsContainer = document.createElement('div');
        hintsContainer.className = 'keyboard-hints text-muted small mt-3';
        hintsContainer.innerHTML = `
            <div class="d-flex justify-content-between">
                <span><kbd>Ctrl</kbd> + <kbd>Enter</kbd> to submit</span>
                <span><kbd>Esc</kbd> to clear</span>
            </div>
        `;
        this.form.appendChild(hintsContainer);
    }

    setupErrorRecovery() {
        // Auto-clear errors on field focus
        [this.usernameField, this.passwordField].forEach(field => {
            if (field) {
                field.addEventListener('focus', () => {
                    this.hideError();
                });
            }
        });

        // Clear button functionality
        const clearButton = document.createElement('button');
        clearButton.type = 'button';
        clearButton.className = 'btn btn-link btn-sm clear-form';
        clearButton.innerHTML = '<i class="fas fa-times"></i> Clear Form';
        clearButton.addEventListener('click', () => this.clearForm());
        
        const formActions = this.form.querySelector('.form-actions');
        if (formActions) {
            formActions.appendChild(clearButton);
        }
    }

    clearForm() {
        this.form.reset();
        this.hideError();
        
        // Clear validation states
        this.form.querySelectorAll('.is-valid, .is-invalid').forEach(field => {
            field.classList.remove('is-valid', 'is-invalid');
        });

        // Focus username field
        if (this.usernameField) {
            this.usernameField.focus();
        }
    }

    focusFirstError() {
        const firstInvalid = this.form.querySelector('.is-invalid');
        if (firstInvalid) {
            firstInvalid.focus();
        } else if (this.usernameField) {
            this.usernameField.focus();
        }
    }

    focusUsernameField() {
        if (this.usernameField) {
            this.usernameField.select();
            this.usernameField.focus();
        }
    }

    setupAnalytics() {
        // Basic interaction tracking (privacy-conscious)
        this.trackInteraction = (action, details = {}) => {
            // Only track in development or if analytics is explicitly enabled
            if (window.location.hostname === 'localhost' || window.analyticsEnabled) {
                console.log('Login Interaction:', { action, details, timestamp: new Date().toISOString() });
                
                // Could integrate with analytics service here
                // e.g., gtag('event', action, details);
            }
        };

        // Track basic interactions
        if (this.usernameField) {
            this.usernameField.addEventListener('focus', () => {
                this.trackInteraction('username_focus');
            });
        }

        if (this.passwordField) {
            this.passwordField.addEventListener('focus', () => {
                this.trackInteraction('password_focus');
            });
        }

        this.form.addEventListener('submit', () => {
            this.trackInteraction('form_submit');
        });
    }
}

// Enhanced CSS for better UX
const enhancedLoginStyles = `
<style>
.enhanced-login {
    position: relative;
}

.login-loading-overlay {
    position: absolute;
    top: 0;
    left: 0;
    right: 0;
    bottom: 0;
    background: rgba(255, 255, 255, 0.95);
    display: flex;
    align-items: center;
    justify-content: center;
    z-index: 1000;
    border-radius: var(--radius-lg);
}

.loading-spinner {
    text-align: center;
    color: var(--text-primary);
}

.password-toggle {
    border-left: none !important;
    border-top-left-radius: 0;
    border-bottom-left-radius: 0;
}

.input-group .form-control {
    border-top-right-radius: 0;
    border-bottom-right-radius: 0;
}

.caps-lock-warning {
    font-size: 0.875rem;
    padding: 0.5rem;
    margin-bottom: 0;
}

.login-error {
    animation: slideDown 0.3s ease-out;
}

@keyframes slideDown {
    from {
        opacity: 0;
        transform: translateY(-10px);
    }
    to {
        opacity: 1;
        transform: translateY(0);
    }
}

.keyboard-hints {
    opacity: 0.7;
    transition: opacity 0.3s ease;
}

.keyboard-hints:hover {
    opacity: 1;
}

.keyboard-hints kbd {
    background-color: var(--gray-100);
    border: 1px solid var(--gray-300);
    border-radius: 3px;
    padding: 2px 4px;
    font-size: 0.75rem;
}

.clear-form {
    opacity: 0.7;
    text-decoration: none !important;
}

.clear-form:hover {
    opacity: 1;
    color: var(--danger-600) !important;
}

.form-group.has-icon .input-group .form-control {
    padding-left: 3rem;
}

/* Enhanced error states */
.is-invalid {
    animation: shake 0.5s ease-in-out;
}

@keyframes shake {
    0%, 20%, 40%, 60%, 80% { transform: translateX(0); }
    10%, 30%, 50%, 70% { transform: translateX(-3px); }
    15%, 35%, 55%, 75% { transform: translateX(3px); }
}

/* Improved focus states */
.enhanced-login .form-control:focus {
    border-color: var(--primary-500);
    box-shadow: 0 0 0 0.25rem rgba(14, 165, 233, 0.25);
    transform: translateY(-1px);
    transition: all 0.2s ease;
}

/* Loading button animation */
.btn .fa-spinner {
    animation: spin 1s linear infinite;
}

@keyframes spin {
    from { transform: rotate(0deg); }
    to { transform: rotate(360deg); }
}

/* Mobile optimizations */
@media (max-width: 576px) {
    .keyboard-hints {
        display: none;
    }
    
    .login-loading-overlay .loading-spinner p {
        font-size: 0.875rem;
    }
}

/* Dark theme support */
[data-theme="dark"] .login-loading-overlay {
    background: rgba(30, 41, 59, 0.95);
}

[data-theme="dark"] .keyboard-hints kbd {
    background-color: var(--gray-700);
    border-color: var(--gray-600);
    color: var(--gray-200);
}
</style>
`;

// Initialize enhanced login when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    // Add enhanced styles
    document.head.insertAdjacentHTML('beforeend', enhancedLoginStyles);
    
    // Initialize enhanced login
    if (document.querySelector('form') && window.location.pathname.includes('login')) {
        window.enhancedLogin = new EnhancedLogin();
    }
});

// Export for testing
if (typeof module !== 'undefined' && module.exports) {
    module.exports = EnhancedLogin;
}