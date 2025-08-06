/**
 * Accessibility Enhancements
 * WCAG 2.1 AA compliance improvements and inclusive design features
 */

class AccessibilityEnhancer {
    constructor() {
        this.preferences = this.loadUserPreferences();
        this.init();
    }

    init() {
        this.setupKeyboardNavigation();
        this.setupScreenReaderSupport();
        this.setupFocusManagement();
        this.setupColorContrastToggle();
        this.setupMotionPreferences();
        this.setupTextSizeControls();
        this.setupSkipLinks();
        this.announcePageLoad();
    }

    // ===== KEYBOARD NAVIGATION ===== //
    setupKeyboardNavigation() {
        // Trap focus in modals
        this.setupModalFocusTrap();
        
        // Enhanced keyboard shortcuts
        document.addEventListener('keydown', (e) => {
            // Alt + M for main content
            if (e.altKey && e.key === 'm') {
                e.preventDefault();
                const main = document.querySelector('main, #main-content');
                if (main) {
                    main.setAttribute('tabindex', '-1');
                    main.focus();
                }
            }
            
            // Alt + N for navigation
            if (e.altKey && e.key === 'n') {
                e.preventDefault();
                const nav = document.querySelector('nav, .navbar');
                if (nav) {
                    const firstLink = nav.querySelector('a, button');
                    if (firstLink) firstLink.focus();
                }
            }
            
            // Escape to close any open elements
            if (e.key === 'Escape') {
                this.closeAllDropdowns();
                this.clearFocusTrap();
            }
        });

        // Improve tab navigation
        this.enhanceTabNavigation();
    }

    setupModalFocusTrap() {
        document.addEventListener('show.bs.modal', (e) => {
            const modal = e.target;
            this.trapFocus(modal);
        });

        document.addEventListener('hidden.bs.modal', (e) => {
            this.clearFocusTrap();
        });
    }

    trapFocus(container) {
        const focusableElements = container.querySelectorAll(
            'a[href], button:not([disabled]), textarea:not([disabled]), ' +
            'input[type="text"]:not([disabled]), input[type="radio"]:not([disabled]), ' +
            'input[type="checkbox"]:not([disabled]), select:not([disabled]), ' +
            '[tabindex]:not([tabindex="-1"]):not([disabled])'
        );

        if (focusableElements.length === 0) return;

        const firstElement = focusableElements[0];
        const lastElement = focusableElements[focusableElements.length - 1];

        container.addEventListener('keydown', (e) => {
            if (e.key === 'Tab') {
                if (e.shiftKey) {
                    if (document.activeElement === firstElement) {
                        e.preventDefault();
                        lastElement.focus();
                    }
                } else {
                    if (document.activeElement === lastElement) {
                        e.preventDefault();
                        firstElement.focus();
                    }
                }
            }
        });

        // Focus first element
        setTimeout(() => firstElement.focus(), 100);
    }

    enhanceTabNavigation() {
        // Add visible focus indicators
        const style = document.createElement('style');
        style.textContent = `
            .focus-visible, 
            :focus-visible {
                outline: 3px solid var(--primary-500) !important;
                outline-offset: 2px !important;
                box-shadow: 0 0 0 5px rgba(14, 165, 233, 0.3) !important;
            }
            
            /* Enhanced focus for form elements */
            .form-control:focus-visible {
                border-color: var(--primary-500) !important;
                transform: translateY(-1px);
                transition: all 0.2s ease;
            }
            
            /* Skip link styling */
            .skip-link:focus {
                position: absolute;
                top: 0;
                left: 0;
                background: var(--primary-600);
                color: white;
                padding: 1rem;
                text-decoration: none;
                z-index: 9999;
                border-radius: 0 0 0.5rem 0;
                font-weight: 600;
                box-shadow: 0 4px 12px rgba(0,0,0,0.3);
            }
        `;
        document.head.appendChild(style);
    }

    // ===== SCREEN READER SUPPORT ===== //
    setupScreenReaderSupport() {
        // Create live region for announcements
        this.createLiveRegion();
        
        // Enhanced form labels and descriptions
        this.enhanceFormAccessibility();
        
        // Add ARIA landmarks
        this.addAriaLandmarks();
        
        // Improve button accessibility
        this.improveButtonAccessibility();
    }

    createLiveRegion() {
        if (document.getElementById('sr-live-region')) return;

        const liveRegion = document.createElement('div');
        liveRegion.id = 'sr-live-region';
        liveRegion.setAttribute('aria-live', 'polite');
        liveRegion.setAttribute('aria-atomic', 'true');
        liveRegion.className = 'sr-only';
        liveRegion.style.cssText = `
            position: absolute;
            left: -10000px;
            width: 1px;
            height: 1px;
            overflow: hidden;
        `;
        document.body.appendChild(liveRegion);
    }

    announce(message, priority = 'polite') {
        const liveRegion = document.getElementById('sr-live-region');
        if (liveRegion) {
            liveRegion.setAttribute('aria-live', priority);
            liveRegion.textContent = message;
            
            // Clear after announcement
            setTimeout(() => {
                liveRegion.textContent = '';
            }, 1000);
        }
    }

    enhanceFormAccessibility() {
        // Add aria-describedby for form fields with help text
        document.querySelectorAll('.form-control').forEach(input => {
            const helpText = input.parentNode.querySelector('.form-text, .text-muted, small');
            const errorText = input.parentNode.querySelector('.invalid-feedback');
            
            let describedBy = [];
            
            if (helpText && !helpText.id) {
                helpText.id = `help-${input.name || input.id || Date.now()}`;
                describedBy.push(helpText.id);
            }
            
            if (errorText && !errorText.id) {
                errorText.id = `error-${input.name || input.id || Date.now()}`;
                describedBy.push(errorText.id);
            }
            
            if (describedBy.length > 0) {
                input.setAttribute('aria-describedby', describedBy.join(' '));
            }
        });

        // Enhanced error announcements
        document.addEventListener('invalid', (e) => {
            const field = e.target;
            const fieldName = field.getAttribute('aria-label') || 
                            field.previousElementSibling?.textContent || 
                            field.name || 'Field';
            this.announce(`${fieldName}: ${field.validationMessage}`, 'assertive');
        }, true);
    }

    addAriaLandmarks() {
        // Add landmark roles if missing
        const nav = document.querySelector('nav:not([role])');
        if (nav) nav.setAttribute('role', 'navigation');
        
        const main = document.querySelector('main:not([role])');
        if (main) main.setAttribute('role', 'main');
        
        const footer = document.querySelector('footer:not([role])');
        if (footer) footer.setAttribute('role', 'contentinfo');
    }

    improveButtonAccessibility() {
        // Add meaningful labels to icon-only buttons
        document.querySelectorAll('button').forEach(button => {
            if (!button.getAttribute('aria-label') && !button.textContent.trim()) {
                const icon = button.querySelector('i[class*="fa-"]');
                if (icon) {
                    const iconClass = icon.className;
                    let label = 'Button';
                    
                    if (iconClass.includes('fa-eye')) label = 'Show password';
                    else if (iconClass.includes('fa-eye-slash')) label = 'Hide password';
                    else if (iconClass.includes('fa-times')) label = 'Close';
                    else if (iconClass.includes('fa-plus')) label = 'Add';
                    else if (iconClass.includes('fa-edit')) label = 'Edit';
                    else if (iconClass.includes('fa-trash')) label = 'Delete';
                    
                    button.setAttribute('aria-label', label);
                }
            }
        });
    }

    // ===== FOCUS MANAGEMENT ===== //
    setupFocusManagement() {
        // Manage focus on SPA-like navigation
        this.manageFocusOnNavigation();
        
        // Restore focus after modal close
        this.manageFocusAfterModal();
        
        // Skip to content functionality
        this.setupSkipLinks();
    }

    manageFocusOnNavigation() {
        // Focus management for AJAX content updates
        document.addEventListener('DOMContentLoaded', () => {
            const h1 = document.querySelector('h1');
            if (h1 && !h1.hasAttribute('tabindex')) {
                h1.setAttribute('tabindex', '-1');
            }
        });
    }

    manageFocusAfterModal() {
        let modalTrigger = null;
        
        document.addEventListener('show.bs.modal', (e) => {
            modalTrigger = document.activeElement;
        });
        
        document.addEventListener('hidden.bs.modal', () => {
            if (modalTrigger) {
                modalTrigger.focus();
                modalTrigger = null;
            }
        });
    }

    setupSkipLinks() {
        const skipLink = document.querySelector('.skip-link, [href="#main-content"]');
        if (!skipLink) {
            const link = document.createElement('a');
            link.href = '#main-content';
            link.className = 'skip-link';
            link.textContent = 'Skip to main content';
            document.body.insertBefore(link, document.body.firstChild);
        }
    }

    // ===== COLOR & CONTRAST ===== //
    setupColorContrastToggle() {
        const contrastToggle = document.createElement('button');
        contrastToggle.className = 'contrast-toggle btn btn-outline-secondary btn-sm';
        contrastToggle.innerHTML = '<i class="fas fa-adjust"></i>';
        contrastToggle.setAttribute('aria-label', 'Toggle high contrast mode');
        contrastToggle.title = 'High contrast mode';
        
        // Add to page (near theme toggle if it exists)
        const themeToggle = document.querySelector('.theme-toggle');
        if (themeToggle) {
            themeToggle.parentNode.insertBefore(contrastToggle, themeToggle.nextSibling);
        } else {
            document.body.appendChild(contrastToggle);
        }

        // Position the contrast toggle
        contrastToggle.style.cssText = `
            position: fixed;
            top: 50%;
            right: 5rem;
            transform: translateY(-50%);
            z-index: 1000;
            opacity: 0.8;
            transition: opacity 0.3s ease;
        `;

        contrastToggle.addEventListener('click', () => {
            this.toggleHighContrast();
        });

        // Restore contrast preference
        if (this.preferences.highContrast) {
            this.enableHighContrast();
        }
    }

    toggleHighContrast() {
        const isEnabled = document.documentElement.classList.contains('high-contrast');
        
        if (isEnabled) {
            this.disableHighContrast();
        } else {
            this.enableHighContrast();
        }
        
        this.preferences.highContrast = !isEnabled;
        this.saveUserPreferences();
    }

    enableHighContrast() {
        document.documentElement.classList.add('high-contrast');
        this.announce('High contrast mode enabled');
        
        // Add high contrast styles
        if (!document.getElementById('high-contrast-styles')) {
            const style = document.createElement('style');
            style.id = 'high-contrast-styles';
            style.textContent = `
                .high-contrast {
                    --text-primary: #000000;
                    --text-secondary: #000000;
                    --bg-primary: #ffffff;
                    --bg-secondary: #ffffff;
                    --border-color: #000000;
                    --primary-500: #0066cc;
                    --danger-500: #cc0000;
                    --success-500: #006600;
                }
                
                .high-contrast .form-control,
                .high-contrast .btn {
                    border: 2px solid #000000 !important;
                }
                
                .high-contrast .btn-primary {
                    background: #000000 !important;
                    border-color: #000000 !important;
                    color: #ffffff !important;
                }
                
                .high-contrast .btn-primary:hover {
                    background: #333333 !important;
                }
                
                .high-contrast a {
                    color: #0066cc !important;
                    text-decoration: underline !important;
                }
            `;
            document.head.appendChild(style);
        }
    }

    disableHighContrast() {
        document.documentElement.classList.remove('high-contrast');
        this.announce('High contrast mode disabled');
    }

    // ===== MOTION PREFERENCES ===== //
    setupMotionPreferences() {
        // Respect user's motion preferences
        const prefersReducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
        
        if (prefersReducedMotion.matches) {
            this.disableAnimations();
        }
        
        prefersReducedMotion.addEventListener('change', (e) => {
            if (e.matches) {
                this.disableAnimations();
            } else {
                this.enableAnimations();
            }
        });
        
        // Motion toggle for user control
        this.addMotionToggle();
    }

    disableAnimations() {
        document.documentElement.classList.add('reduced-motion');
        
        if (!document.getElementById('reduced-motion-styles')) {
            const style = document.createElement('style');
            style.id = 'reduced-motion-styles';
            style.textContent = `
                .reduced-motion *,
                .reduced-motion *::before,
                .reduced-motion *::after {
                    animation-duration: 0.01ms !important;
                    animation-iteration-count: 1 !important;
                    transition-duration: 0.01ms !important;
                    scroll-behavior: auto !important;
                }
            `;
            document.head.appendChild(style);
        }
    }

    enableAnimations() {
        document.documentElement.classList.remove('reduced-motion');
    }

    addMotionToggle() {
        const motionToggle = document.createElement('button');
        motionToggle.className = 'motion-toggle btn btn-outline-secondary btn-sm';
        motionToggle.innerHTML = '<i class="fas fa-running"></i>';
        motionToggle.setAttribute('aria-label', 'Toggle animations');
        motionToggle.title = 'Toggle animations';
        
        // Position next to other accessibility controls
        const contrastToggle = document.querySelector('.contrast-toggle');
        if (contrastToggle) {
            contrastToggle.parentNode.insertBefore(motionToggle, contrastToggle.nextSibling);
            motionToggle.style.cssText = `
                position: fixed;
                top: 50%;
                right: 8rem;
                transform: translateY(-50%);
                z-index: 1000;
                opacity: 0.8;
                transition: opacity 0.3s ease;
            `;
        }

        motionToggle.addEventListener('click', () => {
            const isReduced = document.documentElement.classList.contains('reduced-motion');
            if (isReduced) {
                this.enableAnimations();
                this.announce('Animations enabled');
                motionToggle.innerHTML = '<i class="fas fa-running"></i>';
            } else {
                this.disableAnimations();
                this.announce('Animations disabled');
                motionToggle.innerHTML = '<i class="fas fa-pause"></i>';
            }
            
            this.preferences.reduceMotion = !isReduced;
            this.saveUserPreferences();
        });
    }

    // ===== TEXT SIZE CONTROLS ===== //
    setupTextSizeControls() {
        const textControls = document.createElement('div');
        textControls.className = 'text-size-controls';
        textControls.style.cssText = `
            position: fixed;
            top: 10px;
            right: 10px;
            z-index: 1001;
            display: flex;
            gap: 0.5rem;
            opacity: 0.8;
        `;
        
        textControls.innerHTML = `
            <button class="btn btn-sm btn-outline-secondary" id="text-smaller" aria-label="Decrease text size">
                <i class="fas fa-minus"></i> A
            </button>
            <button class="btn btn-sm btn-outline-secondary" id="text-larger" aria-label="Increase text size">
                <i class="fas fa-plus"></i> A
            </button>
            <button class="btn btn-sm btn-outline-secondary" id="text-reset" aria-label="Reset text size">
                <i class="fas fa-undo"></i>
            </button>
        `;
        
        document.body.appendChild(textControls);
        
        // Event handlers
        document.getElementById('text-smaller').addEventListener('click', () => {
            this.changeTextSize(-1);
        });
        
        document.getElementById('text-larger').addEventListener('click', () => {
            this.changeTextSize(1);
        });
        
        document.getElementById('text-reset').addEventListener('click', () => {
            this.resetTextSize();
        });
        
        // Apply saved text size
        if (this.preferences.fontSize !== 100) {
            this.applyTextSize(this.preferences.fontSize);
        }
    }

    changeTextSize(direction) {
        const current = this.preferences.fontSize || 100;
        const newSize = Math.max(75, Math.min(150, current + (direction * 10)));
        
        this.applyTextSize(newSize);
        this.preferences.fontSize = newSize;
        this.saveUserPreferences();
        
        this.announce(`Text size ${direction > 0 ? 'increased' : 'decreased'} to ${newSize}%`);
    }

    resetTextSize() {
        this.applyTextSize(100);
        this.preferences.fontSize = 100;
        this.saveUserPreferences();
        this.announce('Text size reset to default');
    }

    applyTextSize(percentage) {
        document.documentElement.style.fontSize = `${percentage}%`;
    }

    // ===== UTILITY METHODS ===== //
    closeAllDropdowns() {
        document.querySelectorAll('.dropdown-menu.show').forEach(dropdown => {
            const button = dropdown.previousElementSibling;
            if (button) {
                const bsDropdown = bootstrap.Dropdown.getInstance(button);
                if (bsDropdown) bsDropdown.hide();
            }
        });
    }

    clearFocusTrap() {
        // Remove focus trap event listeners
        document.querySelectorAll('[data-focus-trapped]').forEach(el => {
            el.removeAttribute('data-focus-trapped');
        });
    }

    announcePageLoad() {
        // Announce page title and main content to screen readers
        setTimeout(() => {
            const title = document.title;
            const heading = document.querySelector('h1');
            const announcement = heading ? 
                `${title}. Main content: ${heading.textContent}` : 
                title;
            this.announce(announcement);
        }, 1000);
    }

    // ===== PREFERENCES MANAGEMENT ===== //
    loadUserPreferences() {
        try {
            const saved = localStorage.getItem('accessibility-preferences');
            return saved ? JSON.parse(saved) : {
                highContrast: false,
                reduceMotion: false,
                fontSize: 100
            };
        } catch {
            return {
                highContrast: false,
                reduceMotion: false,
                fontSize: 100
            };
        }
    }

    saveUserPreferences() {
        try {
            localStorage.setItem('accessibility-preferences', JSON.stringify(this.preferences));
        } catch (e) {
            console.warn('Unable to save accessibility preferences:', e);
        }
    }
}

// Initialize accessibility enhancements
document.addEventListener('DOMContentLoaded', () => {
    window.accessibilityEnhancer = new AccessibilityEnhancer();
    
    // Add no-js fallback class removal
    document.documentElement.classList.remove('no-js');
    document.documentElement.classList.add('js-enabled');
});

// Export for testing
if (typeof module !== 'undefined' && module.exports) {
    module.exports = AccessibilityEnhancer;
}