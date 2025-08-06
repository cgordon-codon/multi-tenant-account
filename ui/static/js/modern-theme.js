/**
 * Modern Theme JavaScript
 * Handles theme switching, animations, and interactive features
 */

class ModernTheme {
  constructor() {
    this.init();
  }

  init() {
    this.setupThemeToggle();
    this.setupAnimations();
    this.setupFormEnhancements();
    this.setupLoadingStates();
    this.setupKeyboardNavigation();
    this.restoreTheme();
  }

  // Theme Management
  setupThemeToggle() {
    // Create theme toggle button
    const toggleButton = document.createElement('button');
    toggleButton.className = 'theme-toggle';
    toggleButton.innerHTML = '<i class="fas fa-moon"></i>';
    toggleButton.setAttribute('aria-label', 'Toggle dark mode');
    toggleButton.setAttribute('title', 'Toggle dark mode');
    
    // Add to page
    document.body.appendChild(toggleButton);
    
    // Handle theme toggle
    toggleButton.addEventListener('click', () => {
      this.toggleTheme();
    });

    // Keyboard shortcut (Ctrl/Cmd + Shift + D)
    document.addEventListener('keydown', (e) => {
      if ((e.ctrlKey || e.metaKey) && e.shiftKey && e.key === 'D') {
        e.preventDefault();
        this.toggleTheme();
      }
    });
  }

  toggleTheme() {
    const html = document.documentElement;
    const currentTheme = html.getAttribute('data-theme');
    const newTheme = currentTheme === 'dark' ? 'light' : 'dark';
    
    html.setAttribute('data-theme', newTheme);
    localStorage.setItem('theme', newTheme);
    
    // Update toggle button icon
    const toggleButton = document.querySelector('.theme-toggle i');
    toggleButton.className = newTheme === 'dark' ? 'fas fa-sun' : 'fas fa-moon';
    
    // Announce to screen readers
    this.announceThemeChange(newTheme);
  }

  restoreTheme() {
    const savedTheme = localStorage.getItem('theme');
    const prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
    const theme = savedTheme || (prefersDark ? 'dark' : 'light');
    
    document.documentElement.setAttribute('data-theme', theme);
    
    // Update toggle button icon
    const toggleButton = document.querySelector('.theme-toggle i');
    if (toggleButton) {
      toggleButton.className = theme === 'dark' ? 'fas fa-sun' : 'fas fa-moon';
    }
  }

  announceThemeChange(theme) {
    const announcement = document.createElement('div');
    announcement.setAttribute('aria-live', 'polite');
    announcement.setAttribute('aria-atomic', 'true');
    announcement.className = 'sr-only';
    announcement.textContent = `Switched to ${theme} theme`;
    document.body.appendChild(announcement);
    
    setTimeout(() => {
      document.body.removeChild(announcement);
    }, 1000);
  }

  // Animation Enhancements
  setupAnimations() {
    // Intersection Observer for fade-in animations
    const observerOptions = {
      threshold: 0.1,
      rootMargin: '0px 0px -50px 0px'
    };

    const observer = new IntersectionObserver((entries) => {
      entries.forEach(entry => {
        if (entry.isIntersecting) {
          entry.target.classList.add('animate-in');
        }
      });
    }, observerOptions);

    // Observe cards and main content areas
    document.querySelectorAll('.card, .alert, main > *').forEach(el => {
      el.classList.add('animate-fade-in');
      observer.observe(el);
    });

    // Add CSS for animations
    this.addAnimationStyles();
  }

  addAnimationStyles() {
    const style = document.createElement('style');
    style.textContent = `
      .animate-fade-in {
        opacity: 0;
        transform: translateY(20px);
        transition: opacity 0.6s ease-out, transform 0.6s ease-out;
      }
      
      .animate-fade-in.animate-in {
        opacity: 1;
        transform: translateY(0);
      }
      
      @media (prefers-reduced-motion: reduce) {
        .animate-fade-in {
          opacity: 1;
          transform: none;
          transition: none;
        }
      }
    `;
    document.head.appendChild(style);
  }

  // Form Enhancements
  setupFormEnhancements() {
    // Enhanced form validation feedback
    document.querySelectorAll('form').forEach(form => {
      form.addEventListener('submit', (e) => {
        this.validateForm(form, e);
      });
    });

    // Real-time validation
    document.querySelectorAll('input, textarea, select').forEach(input => {
      input.addEventListener('blur', () => {
        this.validateField(input);
      });

      input.addEventListener('input', () => {
        this.clearFieldError(input);
      });
    });

    // Password strength indicator
    document.querySelectorAll('input[type="password"]').forEach(input => {
      if (input.name.includes('password') && !input.name.includes('confirm')) {
        this.addPasswordStrengthIndicator(input);
      }
    });
  }

  validateForm(form, event) {
    let isValid = true;
    const inputs = form.querySelectorAll('input[required], textarea[required], select[required]');
    
    inputs.forEach(input => {
      if (!this.validateField(input)) {
        isValid = false;
      }
    });

    if (!isValid) {
      event.preventDefault();
      this.focusFirstError(form);
    }
  }

  validateField(input) {
    const value = input.value.trim();
    const isRequired = input.hasAttribute('required');
    let isValid = true;
    let errorMessage = '';

    // Clear previous errors
    this.clearFieldError(input);

    // Required field validation
    if (isRequired && !value) {
      isValid = false;
      errorMessage = 'This field is required';
    }

    // Email validation
    if (input.type === 'email' && value) {
      const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
      if (!emailRegex.test(value)) {
        isValid = false;
        errorMessage = 'Please enter a valid email address';
      }
    }

    // Password validation
    if (input.type === 'password' && value && input.name.includes('password')) {
      if (value.length < 8) {
        isValid = false;
        errorMessage = 'Password must be at least 8 characters long';
      }
    }

    // Confirm password validation
    if (input.name.includes('confirm') && input.type === 'password') {
      const passwordField = input.form.querySelector('input[name*="password"]:not([name*="confirm"])');
      if (passwordField && value !== passwordField.value) {
        isValid = false;
        errorMessage = 'Passwords do not match';
      }
    }

    if (!isValid) {
      this.showFieldError(input, errorMessage);
    }

    return isValid;
  }

  showFieldError(input, message) {
    input.classList.add('is-invalid');
    
    let errorDiv = input.parentNode.querySelector('.invalid-feedback');
    if (!errorDiv) {
      errorDiv = document.createElement('div');
      errorDiv.className = 'invalid-feedback';
      input.parentNode.appendChild(errorDiv);
    }
    
    errorDiv.textContent = message;
    errorDiv.style.display = 'block';
  }

  clearFieldError(input) {
    input.classList.remove('is-invalid');
    const errorDiv = input.parentNode.querySelector('.invalid-feedback');
    if (errorDiv) {
      errorDiv.style.display = 'none';
    }
  }

  focusFirstError(form) {
    const firstError = form.querySelector('.is-invalid');
    if (firstError) {
      firstError.focus();
      firstError.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
  }

  addPasswordStrengthIndicator(input) {
    const container = document.createElement('div');
    container.className = 'password-strength-container mt-2';
    
    const indicator = document.createElement('div');
    indicator.className = 'password-strength-indicator';
    indicator.innerHTML = `
      <div class="strength-bar">
        <div class="strength-fill"></div>
      </div>
      <div class="strength-text">Password strength: <span class="strength-level">Weak</span></div>
    `;
    
    container.appendChild(indicator);
    input.parentNode.appendChild(container);

    // Add styles
    const style = document.createElement('style');
    style.textContent = `
      .password-strength-container {
        margin-top: 0.5rem;
      }
      
      .strength-bar {
        height: 4px;
        background-color: var(--gray-200);
        border-radius: 2px;
        overflow: hidden;
        margin-bottom: 0.25rem;
      }
      
      .strength-fill {
        height: 100%;
        width: 0%;
        transition: all 0.3s ease;
        border-radius: 2px;
      }
      
      .strength-text {
        font-size: 0.75rem;
        color: var(--text-muted);
      }
      
      .strength-level {
        font-weight: 600;
      }
      
      .strength-weak { background-color: var(--danger-500); }
      .strength-fair { background-color: var(--warning-500); }
      .strength-good { background-color: var(--primary-500); }
      .strength-strong { background-color: var(--success-500); }
    `;
    document.head.appendChild(style);

    // Update strength on input
    input.addEventListener('input', () => {
      this.updatePasswordStrength(input, indicator);
    });
  }

  updatePasswordStrength(input, indicator) {
    const password = input.value;
    const strength = this.calculatePasswordStrength(password);
    
    const fill = indicator.querySelector('.strength-fill');
    const level = indicator.querySelector('.strength-level');
    
    fill.className = 'strength-fill';
    
    switch (strength.level) {
      case 0:
        fill.style.width = '0%';
        level.textContent = 'Too short';
        level.style.color = 'var(--danger-600)';
        break;
      case 1:
        fill.style.width = '25%';
        fill.classList.add('strength-weak');
        level.textContent = 'Weak';
        level.style.color = 'var(--danger-600)';
        break;
      case 2:
        fill.style.width = '50%';
        fill.classList.add('strength-fair');
        level.textContent = 'Fair';
        level.style.color = 'var(--warning-600)';
        break;
      case 3:
        fill.style.width = '75%';
        fill.classList.add('strength-good');
        level.textContent = 'Good';
        level.style.color = 'var(--primary-600)';
        break;
      case 4:
        fill.style.width = '100%';
        fill.classList.add('strength-strong');
        level.textContent = 'Strong';
        level.style.color = 'var(--success-600)';
        break;
    }
  }

  calculatePasswordStrength(password) {
    if (password.length < 8) return { level: 0, score: 0 };
    
    let score = 0;
    
    // Length
    if (password.length >= 12) score += 2;
    else if (password.length >= 10) score += 1;
    
    // Character variety
    if (/[a-z]/.test(password)) score += 1;
    if (/[A-Z]/.test(password)) score += 1;
    if (/[0-9]/.test(password)) score += 1;
    if (/[^A-Za-z0-9]/.test(password)) score += 2;
    
    // Common patterns (deduct points)
    if (/(.)\1{2,}/.test(password)) score -= 1; // Repeated characters
    if (/123|abc|qwe/i.test(password)) score -= 1; // Sequential characters
    
    const level = Math.min(Math.max(Math.floor(score / 2), 1), 4);
    return { level, score };
  }

  // Loading States
  setupLoadingStates() {
    // Add loading state to forms
    document.querySelectorAll('form').forEach(form => {
      form.addEventListener('submit', (e) => {
        const submitButton = form.querySelector('button[type="submit"], input[type="submit"]');
        if (submitButton && !form.hasAttribute('data-no-loading')) {
          this.showButtonLoading(submitButton);
        }
      });
    });

    // Add loading state to async buttons
    document.querySelectorAll('[data-loading-text]').forEach(button => {
      button.addEventListener('click', () => {
        this.showButtonLoading(button);
      });
    });
  }

  showButtonLoading(button) {
    const originalText = button.innerHTML;
    const loadingText = button.getAttribute('data-loading-text') || 'Loading...';
    
    button.setAttribute('data-original-text', originalText);
    button.innerHTML = `<i class="fas fa-spinner fa-spin me-2"></i>${loadingText}`;
    button.disabled = true;
    
    // Auto-restore after 5 seconds if no response
    setTimeout(() => {
      this.hideButtonLoading(button);
    }, 5000);
  }

  hideButtonLoading(button) {
    const originalText = button.getAttribute('data-original-text');
    if (originalText) {
      button.innerHTML = originalText;
      button.disabled = false;
      button.removeAttribute('data-original-text');
    }
  }

  // Keyboard Navigation Enhancement
  setupKeyboardNavigation() {
    // Escape key to close modals
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape') {
        const modals = document.querySelectorAll('.modal.show');
        modals.forEach(modal => {
          const modalInstance = bootstrap.Modal.getInstance(modal);
          if (modalInstance) {
            modalInstance.hide();
          }
        });
      }
    });

    // Tab navigation improvements
    this.improveFocusManagement();
  }

  improveFocusManagement() {
    // Add visible focus indicators
    const style = document.createElement('style');
    style.textContent = `
      .focus-visible {
        outline: 2px solid var(--primary-500);
        outline-offset: 2px;
      }
      
      .btn:focus-visible,
      .form-control:focus-visible,
      .form-select:focus-visible {
        outline: 2px solid var(--primary-500);
        outline-offset: 2px;
      }
    `;
    document.head.appendChild(style);
  }

  // Utility Methods
  showToast(message, type = 'info', duration = 5000) {
    const toastContainer = this.getOrCreateToastContainer();
    
    const toast = document.createElement('div');
    toast.className = `toast align-items-center text-white bg-${type} border-0`;
    toast.setAttribute('role', 'alert');
    toast.setAttribute('aria-live', 'assertive');
    toast.setAttribute('aria-atomic', 'true');
    
    toast.innerHTML = `
      <div class="d-flex">
        <div class="toast-body">
          ${message}
        </div>
        <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button>
      </div>
    `;
    
    toastContainer.appendChild(toast);
    
    const bsToast = new bootstrap.Toast(toast, { delay: duration });
    bsToast.show();
    
    toast.addEventListener('hidden.bs.toast', () => {
      toast.remove();
    });
  }

  getOrCreateToastContainer() {
    let container = document.querySelector('.toast-container');
    if (!container) {
      container = document.createElement('div');
      container.className = 'toast-container position-fixed top-0 end-0 p-3';
      container.style.zIndex = '1070';
      document.body.appendChild(container);
    }
    return container;
  }
}

// Initialize when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
  window.modernTheme = new ModernTheme();
});

// System theme change listener
window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', (e) => {
  if (!localStorage.getItem('theme')) {
    const theme = e.matches ? 'dark' : 'light';
    document.documentElement.setAttribute('data-theme', theme);
    
    const toggleButton = document.querySelector('.theme-toggle i');
    if (toggleButton) {
      toggleButton.className = theme === 'dark' ? 'fas fa-sun' : 'fas fa-moon';
    }
  }
});

// Export for use in other scripts
window.ModernTheme = ModernTheme;