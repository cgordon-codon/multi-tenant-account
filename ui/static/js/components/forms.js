/**
 * Advanced Form Components
 * Multi-step wizards, enhanced validation, file uploads, search filters, and modals
 */

class FormManager {
  constructor() {
    this.wizards = new Map();
    this.validators = new Map();
    this.uploaders = new Map();
    this.init();
  }

  init() {
    this.setupFormWizards();
    this.setupFileUploads();
    this.setupSearchFilters();
    this.setupModals();
    this.setupFormValidation();
    this.setupAutoSave();
  }

  setupFormWizards() {
    const wizards = document.querySelectorAll('.form-wizard, [data-wizard]');
    
    wizards.forEach(wizard => {
      this.initializeWizard(wizard);
    });
  }

  initializeWizard(wizard) {
    const steps = wizard.querySelectorAll('.wizard-step');
    const nextBtns = wizard.querySelectorAll('.wizard-next');
    const prevBtns = wizard.querySelectorAll('.wizard-prev');
    const progress = wizard.querySelector('.wizard-progress');
    
    if (steps.length === 0) return;

    const wizardData = {
      currentStep: 0,
      totalSteps: steps.length,
      steps: Array.from(steps),
      isValid: false
    };

    this.wizards.set(wizard, wizardData);

    // Initialize wizard UI
    this.createWizardNavigation(wizard);
    this.updateWizardDisplay(wizard);

    // Setup navigation
    nextBtns.forEach(btn => {
      btn.addEventListener('click', (e) => {
        e.preventDefault();
        this.nextWizardStep(wizard);
      });
    });

    prevBtns.forEach(btn => {
      btn.addEventListener('click', (e) => {
        e.preventDefault();
        this.prevWizardStep(wizard);
      });
    });

    // Setup step validation
    steps.forEach((step, index) => {
      const inputs = step.querySelectorAll('input, select, textarea');
      inputs.forEach(input => {
        input.addEventListener('blur', () => {
          this.validateWizardStep(wizard, index);
        });
      });
    });

    this.addWizardStyles();
  }

  createWizardNavigation(wizard) {
    const wizardData = this.wizards.get(wizard);
    const existingNav = wizard.querySelector('.wizard-navigation');
    
    if (existingNav) return;

    const nav = document.createElement('div');
    nav.className = 'wizard-navigation mb-4';
    
    const progressBar = document.createElement('div');
    progressBar.className = 'wizard-progress-bar';
    
    const steps = document.createElement('div');
    steps.className = 'wizard-steps';
    
    wizardData.steps.forEach((step, index) => {
      const stepTitle = step.getAttribute('data-title') || `Step ${index + 1}`;
      const stepElement = document.createElement('div');
      stepElement.className = `wizard-step-indicator ${index === 0 ? 'active' : ''}`;
      stepElement.innerHTML = `
        <div class="step-number">${index + 1}</div>
        <div class="step-title">${stepTitle}</div>
      `;
      steps.appendChild(stepElement);
    });

    nav.appendChild(progressBar);
    nav.appendChild(steps);
    
    // Insert navigation at the beginning of the wizard
    wizard.insertBefore(nav, wizard.firstChild);
  }

  nextWizardStep(wizard) {
    const wizardData = this.wizards.get(wizard);
    const currentStep = wizardData.currentStep;
    
    // Validate current step
    if (!this.validateWizardStep(wizard, currentStep)) {
      this.showWizardError('Please complete all required fields correctly.');
      return false;
    }

    if (currentStep < wizardData.totalSteps - 1) {
      wizardData.currentStep++;
      this.updateWizardDisplay(wizard);
      this.announceStepChange(wizard, 'next');
    } else {
      // Last step - submit form
      this.submitWizardForm(wizard);
    }
  }

  prevWizardStep(wizard) {
    const wizardData = this.wizards.get(wizard);
    
    if (wizardData.currentStep > 0) {
      wizardData.currentStep--;
      this.updateWizardDisplay(wizard);
      this.announceStepChange(wizard, 'previous');
    }
  }

  updateWizardDisplay(wizard) {
    const wizardData = this.wizards.get(wizard);
    const { currentStep, totalSteps, steps } = wizardData;
    
    // Update step visibility
    steps.forEach((step, index) => {
      step.classList.toggle('active', index === currentStep);
    });

    // Update navigation indicators
    const indicators = wizard.querySelectorAll('.wizard-step-indicator');
    indicators.forEach((indicator, index) => {
      indicator.classList.toggle('active', index === currentStep);
      indicator.classList.toggle('completed', index < currentStep);
    });

    // Update progress bar
    const progressBar = wizard.querySelector('.wizard-progress-bar');
    if (progressBar) {
      const progress = ((currentStep + 1) / totalSteps) * 100;
      progressBar.style.setProperty('--progress', `${progress}%`);
    }

    // Update buttons
    const nextBtn = wizard.querySelector('.wizard-next');
    const prevBtn = wizard.querySelector('.wizard-prev');
    const submitBtn = wizard.querySelector('.wizard-submit');

    if (prevBtn) {
      prevBtn.disabled = currentStep === 0;
    }

    if (nextBtn && submitBtn) {
      const isLastStep = currentStep === totalSteps - 1;
      nextBtn.style.display = isLastStep ? 'none' : '';
      submitBtn.style.display = isLastStep ? '' : 'none';
    }

    // Focus first input in new step
    const firstInput = steps[currentStep].querySelector('input, select, textarea');
    if (firstInput) {
      setTimeout(() => firstInput.focus(), 100);
    }
  }

  validateWizardStep(wizard, stepIndex) {
    const wizardData = this.wizards.get(wizard);
    const step = wizardData.steps[stepIndex];
    const inputs = step.querySelectorAll('input[required], select[required], textarea[required]');
    
    let isValid = true;
    
    inputs.forEach(input => {
      if (!this.validateField(input)) {
        isValid = false;
      }
    });

    // Update step indicator
    const indicator = wizard.querySelectorAll('.wizard-step-indicator')[stepIndex];
    if (indicator) {
      indicator.classList.toggle('invalid', !isValid);
    }

    return isValid;
  }

  validateField(input) {
    const value = input.value.trim();
    const type = input.type;
    let isValid = true;
    let errorMessage = '';

    // Clear previous errors
    this.clearFieldError(input);

    // Required validation
    if (input.hasAttribute('required') && !value) {
      isValid = false;
      errorMessage = 'This field is required';
    }

    // Type-specific validation
    if (value && type === 'email') {
      const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
      if (!emailRegex.test(value)) {
        isValid = false;
        errorMessage = 'Please enter a valid email address';
      }
    }

    if (value && type === 'tel') {
      const phoneRegex = /^\+?[\d\s\-\(\)]+$/;
      if (!phoneRegex.test(value) || value.replace(/\D/g, '').length < 10) {
        isValid = false;
        errorMessage = 'Please enter a valid phone number';
      }
    }

    if (value && type === 'url') {
      try {
        new URL(value);
      } catch {
        isValid = false;
        errorMessage = 'Please enter a valid URL';
      }
    }

    // Custom validation patterns
    const pattern = input.getAttribute('pattern');
    if (value && pattern) {
      const regex = new RegExp(pattern);
      if (!regex.test(value)) {
        isValid = false;
        errorMessage = input.getAttribute('data-pattern-message') || 'Invalid format';
      }
    }

    // Min/Max length
    const minLength = input.getAttribute('minlength');
    const maxLength = input.getAttribute('maxlength');
    
    if (value && minLength && value.length < parseInt(minLength)) {
      isValid = false;
      errorMessage = `Minimum ${minLength} characters required`;
    }
    
    if (value && maxLength && value.length > parseInt(maxLength)) {
      isValid = false;
      errorMessage = `Maximum ${maxLength} characters allowed`;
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
  }

  clearFieldError(input) {
    input.classList.remove('is-invalid');
    const errorDiv = input.parentNode.querySelector('.invalid-feedback');
    if (errorDiv) {
      errorDiv.textContent = '';
    }
  }

  setupFileUploads() {
    const uploaders = document.querySelectorAll('.file-upload, [data-upload]');
    
    uploaders.forEach(uploader => {
      this.createFileUploader(uploader);
    });
  }

  createFileUploader(container) {
    const input = container.querySelector('input[type="file"]') || 
                 document.createElement('input');
    
    if (!input.type) {
      input.type = 'file';
      input.style.display = 'none';
      container.appendChild(input);
    }

    const acceptedTypes = input.getAttribute('accept') || '*/*';
    const multiple = input.hasAttribute('multiple');
    const maxSize = parseInt(container.getAttribute('data-max-size')) || 10 * 1024 * 1024; // 10MB default

    // Create upload UI
    const uploadUI = document.createElement('div');
    uploadUI.className = 'file-upload-ui';
    uploadUI.innerHTML = `
      <div class="upload-area" tabindex="0" role="button" aria-label="Click to select files or drag and drop">
        <div class="upload-icon">
          <i class="fas fa-cloud-upload-alt fa-3x text-primary"></i>
        </div>
        <div class="upload-text">
          <h5>Drop files here or click to select</h5>
          <p class="text-muted">Accepted formats: ${this.formatAcceptedTypes(acceptedTypes)}</p>
          <p class="text-muted small">Maximum size: ${this.formatFileSize(maxSize)}</p>
        </div>
      </div>
      <div class="upload-progress d-none">
        <div class="progress">
          <div class="progress-bar" role="progressbar"></div>
        </div>
        <div class="progress-text text-center mt-2"></div>
      </div>
      <div class="uploaded-files"></div>
    `;

    container.appendChild(uploadUI);

    const uploadArea = uploadUI.querySelector('.upload-area');
    const progressSection = uploadUI.querySelector('.upload-progress');
    const filesSection = uploadUI.querySelector('.uploaded-files');

    // Click to select files
    uploadArea.addEventListener('click', () => input.click());
    uploadArea.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' || e.key === ' ') {
        e.preventDefault();
        input.click();
      }
    });

    // Drag and drop
    uploadArea.addEventListener('dragover', (e) => {
      e.preventDefault();
      uploadArea.classList.add('drag-over');
    });

    uploadArea.addEventListener('dragleave', () => {
      uploadArea.classList.remove('drag-over');
    });

    uploadArea.addEventListener('drop', (e) => {
      e.preventDefault();
      uploadArea.classList.remove('drag-over');
      const files = Array.from(e.dataTransfer.files);
      this.handleFileSelection(files, container, maxSize);
    });

    // File input change
    input.addEventListener('change', (e) => {
      const files = Array.from(e.target.files);
      this.handleFileSelection(files, container, maxSize);
    });

    this.addFileUploadStyles();
  }

  handleFileSelection(files, container, maxSize) {
    const filesSection = container.querySelector('.uploaded-files');
    const progressSection = container.querySelector('.upload-progress');
    
    files.forEach(file => {
      // Validate file size
      if (file.size > maxSize) {
        this.showUploadError(`File "${file.name}" is too large. Maximum size: ${this.formatFileSize(maxSize)}`);
        return;
      }

      // Create file item
      const fileItem = document.createElement('div');
      fileItem.className = 'uploaded-file-item';
      fileItem.innerHTML = `
        <div class="file-info">
          <i class="fas fa-file-alt me-2"></i>
          <div class="file-details">
            <div class="file-name">${file.name}</div>
            <div class="file-size text-muted small">${this.formatFileSize(file.size)}</div>
          </div>
        </div>
        <div class="file-actions">
          <button class="btn btn-sm btn-outline-danger remove-file" title="Remove file">
            <i class="fas fa-times"></i>
          </button>
        </div>
      `;

      filesSection.appendChild(fileItem);

      // Remove file functionality
      const removeBtn = fileItem.querySelector('.remove-file');
      removeBtn.addEventListener('click', () => {
        fileItem.remove();
      });

      // Simulate upload progress
      this.simulateUpload(file, fileItem, progressSection);
    });
  }

  simulateUpload(file, fileItem, progressSection) {
    progressSection.classList.remove('d-none');
    const progressBar = progressSection.querySelector('.progress-bar');
    const progressText = progressSection.querySelector('.progress-text');
    
    let progress = 0;
    const interval = setInterval(() => {
      progress += Math.random() * 15;
      if (progress >= 100) {
        progress = 100;
        clearInterval(interval);
        progressSection.classList.add('d-none');
        fileItem.classList.add('upload-complete');
      }
      
      progressBar.style.width = progress + '%';
      progressBar.setAttribute('aria-valuenow', Math.floor(progress));
      progressText.textContent = `Uploading ${file.name}... ${Math.floor(progress)}%`;
    }, 200);
  }

  formatAcceptedTypes(accept) {
    if (accept === '*/*') return 'All files';
    return accept.split(',').map(type => type.trim()).join(', ');
  }

  formatFileSize(bytes) {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
  }

  setupSearchFilters() {
    const searchInputs = document.querySelectorAll('.search-filter, [data-search-target]');
    
    searchInputs.forEach(input => {
      this.createSearchFilter(input);
    });
  }

  createSearchFilter(input) {
    const targetSelector = input.getAttribute('data-search-target') || '.searchable';
    const targets = document.querySelectorAll(targetSelector);
    
    if (targets.length === 0) return;

    let searchTimeout;
    
    input.addEventListener('input', (e) => {
      clearTimeout(searchTimeout);
      searchTimeout = setTimeout(() => {
        this.performSearch(e.target.value, targets);
      }, 300);
    });

    // Add search icon and clear button
    this.enhanceSearchInput(input);
  }

  enhanceSearchInput(input) {
    if (input.parentNode.classList.contains('search-input-group')) return;

    const wrapper = document.createElement('div');
    wrapper.className = 'input-group search-input-group';
    
    const iconSpan = document.createElement('span');
    iconSpan.className = 'input-group-text';
    iconSpan.innerHTML = '<i class="fas fa-search"></i>';
    
    const clearBtn = document.createElement('button');
    clearBtn.className = 'btn btn-outline-secondary';
    clearBtn.type = 'button';
    clearBtn.innerHTML = '<i class="fas fa-times"></i>';
    clearBtn.title = 'Clear search';
    
    // Insert wrapper
    input.parentNode.insertBefore(wrapper, input);
    wrapper.appendChild(iconSpan);
    wrapper.appendChild(input);
    wrapper.appendChild(clearBtn);

    // Clear functionality
    clearBtn.addEventListener('click', () => {
      input.value = '';
      input.dispatchEvent(new Event('input'));
      input.focus();
    });

    // Show/hide clear button
    input.addEventListener('input', () => {
      clearBtn.style.display = input.value ? '' : 'none';
    });
    
    clearBtn.style.display = 'none'; // Initially hidden
  }

  performSearch(query, targets) {
    const searchTerm = query.toLowerCase().trim();
    
    targets.forEach(target => {
      const text = target.textContent.toLowerCase();
      const matches = !searchTerm || text.includes(searchTerm);
      
      target.style.display = matches ? '' : 'none';
      
      // Highlight matching text
      if (matches && searchTerm) {
        this.highlightText(target, searchTerm);
      } else {
        this.removeHighlight(target);
      }
    });

    // Update search results count
    const visibleCount = Array.from(targets).filter(t => t.style.display !== 'none').length;
    this.updateSearchCount(visibleCount, targets.length);
  }

  highlightText(element, searchTerm) {
    // Simple text highlighting (you might want to use a more sophisticated library)
    const text = element.textContent;
    const regex = new RegExp(`(${searchTerm})`, 'gi');
    const highlightedText = text.replace(regex, '<mark>$1</mark>');
    
    if (highlightedText !== text) {
      element.innerHTML = highlightedText;
    }
  }

  removeHighlight(element) {
    const marks = element.querySelectorAll('mark');
    marks.forEach(mark => {
      mark.outerHTML = mark.textContent;
    });
  }

  updateSearchCount(visible, total) {
    let countElement = document.querySelector('.search-results-count');
    
    if (!countElement) {
      countElement = document.createElement('div');
      countElement.className = 'search-results-count text-muted small mt-2';
      
      const searchGroup = document.querySelector('.search-input-group');
      if (searchGroup) {
        searchGroup.parentNode.insertBefore(countElement, searchGroup.nextSibling);
      }
    }
    
    countElement.textContent = `Showing ${visible} of ${total} results`;
  }

  setupModals() {
    // Enhance existing Bootstrap modals
    const modals = document.querySelectorAll('.modal');
    
    modals.forEach(modal => {
      this.enhanceModal(modal);
    });

    // Create confirmation modal
    this.createConfirmationModal();
  }

  enhanceModal(modal) {
    // Auto-focus first input when modal opens
    modal.addEventListener('shown.bs.modal', () => {
      const firstInput = modal.querySelector('input, select, textarea');
      if (firstInput) {
        firstInput.focus();
      }
    });

    // Form submission in modals
    const form = modal.querySelector('form');
    if (form) {
      form.addEventListener('submit', (e) => {
        if (!this.validateModalForm(form)) {
          e.preventDefault();
        }
      });
    }
  }

  validateModalForm(form) {
    const inputs = form.querySelectorAll('input[required], select[required], textarea[required]');
    let isValid = true;
    
    inputs.forEach(input => {
      if (!this.validateField(input)) {
        isValid = false;
      }
    });
    
    return isValid;
  }

  createConfirmationModal() {
    if (document.getElementById('confirmationModal')) return;

    const modal = document.createElement('div');
    modal.className = 'modal fade';
    modal.id = 'confirmationModal';
    modal.setAttribute('tabindex', '-1');
    modal.innerHTML = `
      <div class="modal-dialog">
        <div class="modal-content">
          <div class="modal-header">
            <h5 class="modal-title">Confirm Action</h5>
            <button type="button" class="btn-close" data-bs-dismiss="modal"></button>
          </div>
          <div class="modal-body">
            <div class="confirmation-icon text-center mb-3">
              <i class="fas fa-question-circle fa-3x text-warning"></i>
            </div>
            <p class="confirmation-message text-center"></p>
          </div>
          <div class="modal-footer">
            <button type="button" class="btn btn-secondary" data-bs-dismiss="modal">Cancel</button>
            <button type="button" class="btn btn-primary confirmation-confirm">Confirm</button>
          </div>
        </div>
      </div>
    `;

    document.body.appendChild(modal);
  }

  showConfirmation(message, onConfirm, options = {}) {
    const modal = document.getElementById('confirmationModal');
    const messageElement = modal.querySelector('.confirmation-message');
    const confirmButton = modal.querySelector('.confirmation-confirm');
    const icon = modal.querySelector('.confirmation-icon i');
    
    messageElement.textContent = message;
    
    // Update icon and button based on type
    const type = options.type || 'warning';
    const buttonText = options.confirmText || 'Confirm';
    const buttonClass = options.buttonClass || 'btn-primary';
    
    icon.className = `fas fa-3x ${this.getConfirmationIcon(type)}`;
    confirmButton.textContent = buttonText;
    confirmButton.className = `btn ${buttonClass}`;
    
    // Set up confirm handler
    const newConfirmButton = confirmButton.cloneNode(true);
    confirmButton.parentNode.replaceChild(newConfirmButton, confirmButton);
    
    newConfirmButton.addEventListener('click', () => {
      onConfirm();
      bootstrap.Modal.getInstance(modal).hide();
    });

    // Show modal
    const bsModal = new bootstrap.Modal(modal);
    bsModal.show();
  }

  getConfirmationIcon(type) {
    const icons = {
      warning: 'fa-exclamation-triangle text-warning',
      danger: 'fa-exclamation-circle text-danger',
      info: 'fa-info-circle text-info',
      success: 'fa-check-circle text-success'
    };
    return icons[type] || icons.warning;
  }

  setupFormValidation() {
    // Real-time validation for all forms
    const forms = document.querySelectorAll('form:not(.form-wizard)');
    
    forms.forEach(form => {
      this.enhanceFormValidation(form);
    });
  }

  enhanceFormValidation(form) {
    const inputs = form.querySelectorAll('input, select, textarea');
    
    inputs.forEach(input => {
      input.addEventListener('blur', () => {
        this.validateField(input);
      });
      
      input.addEventListener('input', () => {
        if (input.classList.contains('is-invalid')) {
          this.validateField(input);
        }
      });
    });

    // Form submission validation
    form.addEventListener('submit', (e) => {
      if (!this.validateForm(form)) {
        e.preventDefault();
        this.focusFirstError(form);
      }
    });
  }

  validateForm(form) {
    const inputs = form.querySelectorAll('input, select, textarea');
    let isValid = true;
    
    inputs.forEach(input => {
      if (!this.validateField(input)) {
        isValid = false;
      }
    });
    
    return isValid;
  }

  focusFirstError(form) {
    const firstError = form.querySelector('.is-invalid');
    if (firstError) {
      firstError.focus();
      firstError.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
  }

  setupAutoSave() {
    const autoSaveForms = document.querySelectorAll('[data-autosave]');
    
    autoSaveForms.forEach(form => {
      this.setupFormAutoSave(form);
    });
  }

  setupFormAutoSave(form) {
    const interval = parseInt(form.getAttribute('data-autosave')) || 30000; // 30 seconds default
    const inputs = form.querySelectorAll('input, select, textarea');
    
    let autoSaveTimer;
    let hasChanges = false;
    
    inputs.forEach(input => {
      input.addEventListener('input', () => {
        hasChanges = true;
        clearTimeout(autoSaveTimer);
        autoSaveTimer = setTimeout(() => {
          if (hasChanges) {
            this.performAutoSave(form);
          }
        }, interval);
      });
    });
  }

  performAutoSave(form) {
    const formData = new FormData(form);
    const data = Object.fromEntries(formData.entries());
    
    // Store in localStorage as backup
    const formId = form.id || 'autosave-form';
    localStorage.setItem(`autosave-${formId}`, JSON.stringify({
      data: data,
      timestamp: Date.now()
    }));

    // Show auto-save indicator
    this.showAutoSaveStatus('saved');
  }

  showAutoSaveStatus(status) {
    let indicator = document.querySelector('.autosave-indicator');
    
    if (!indicator) {
      indicator = document.createElement('div');
      indicator.className = 'autosave-indicator';
      document.body.appendChild(indicator);
    }
    
    const messages = {
      saving: '<i class="fas fa-spinner fa-spin"></i> Saving...',
      saved: '<i class="fas fa-check text-success"></i> Saved',
      error: '<i class="fas fa-exclamation-triangle text-danger"></i> Save failed'
    };
    
    indicator.innerHTML = messages[status] || messages.saved;
    indicator.classList.add('show');
    
    setTimeout(() => {
      indicator.classList.remove('show');
    }, 2000);
  }

  addWizardStyles() {
    if (document.querySelector('#wizard-styles')) return;

    const style = document.createElement('style');
    style.id = 'wizard-styles';
    style.textContent = `
      .form-wizard {
        background: white;
        border-radius: var(--radius-lg);
        box-shadow: var(--shadow-lg);
        overflow: hidden;
      }
      
      .wizard-navigation {
        background: var(--gray-50);
        padding: 2rem;
        border-bottom: 1px solid var(--border-light);
      }
      
      .wizard-progress-bar {
        height: 4px;
        background: var(--gray-200);
        border-radius: 2px;
        margin-bottom: 2rem;
        position: relative;
        overflow: hidden;
      }
      
      .wizard-progress-bar::before {
        content: '';
        position: absolute;
        top: 0;
        left: 0;
        height: 100%;
        width: var(--progress, 0%);
        background: linear-gradient(90deg, var(--primary-500), var(--primary-600));
        border-radius: 2px;
        transition: width 0.3s ease;
      }
      
      .wizard-steps {
        display: flex;
        justify-content: space-between;
        align-items: center;
      }
      
      .wizard-step-indicator {
        text-align: center;
        flex: 1;
      }
      
      .step-number {
        width: 40px;
        height: 40px;
        border-radius: 50%;
        background: var(--gray-300);
        color: var(--gray-600);
        display: flex;
        align-items: center;
        justify-content: center;
        margin: 0 auto 0.5rem;
        font-weight: 600;
        transition: all 0.3s ease;
      }
      
      .wizard-step-indicator.active .step-number {
        background: var(--primary-500);
        color: white;
      }
      
      .wizard-step-indicator.completed .step-number {
        background: var(--success-500);
        color: white;
      }
      
      .wizard-step-indicator.invalid .step-number {
        background: var(--danger-500);
        color: white;
      }
      
      .step-title {
        font-size: 0.875rem;
        color: var(--text-muted);
        font-weight: 500;
      }
      
      .wizard-step-indicator.active .step-title {
        color: var(--primary-600);
        font-weight: 600;
      }
      
      .wizard-step {
        display: none;
        padding: 2rem;
      }
      
      .wizard-step.active {
        display: block;
      }
      
      .wizard-actions {
        padding: 1.5rem 2rem;
        background: var(--gray-50);
        border-top: 1px solid var(--border-light);
        display: flex;
        justify-content: space-between;
      }
      
      .file-upload-ui {
        border: 2px dashed var(--border-light);
        border-radius: var(--radius-lg);
        padding: 2rem;
        text-align: center;
        transition: all 0.3s ease;
      }
      
      .upload-area {
        cursor: pointer;
        padding: 2rem;
        border-radius: var(--radius-md);
        transition: all 0.3s ease;
      }
      
      .upload-area:hover,
      .upload-area.drag-over {
        background: var(--primary-50);
        border-color: var(--primary-300);
      }
      
      .upload-area:focus {
        outline: 2px solid var(--primary-500);
        outline-offset: 2px;
      }
      
      .uploaded-file-item {
        display: flex;
        align-items: center;
        justify-content: space-between;
        padding: 1rem;
        margin: 0.5rem 0;
        background: var(--gray-50);
        border-radius: var(--radius-md);
        border: 1px solid var(--border-light);
      }
      
      .uploaded-file-item.upload-complete {
        background: var(--success-50);
        border-color: var(--success-200);
      }
      
      .file-info {
        display: flex;
        align-items: center;
        flex: 1;
      }
      
      .file-details {
        margin-left: 0.5rem;
      }
      
      .file-name {
        font-weight: 500;
        color: var(--text-primary);
      }
      
      .search-input-group .form-control {
        border-left: none;
        border-right: none;
      }
      
      .search-input-group .input-group-text {
        background: var(--gray-50);
        border-right: none;
      }
      
      .search-input-group .btn {
        border-left: none;
      }
      
      .autosave-indicator {
        position: fixed;
        top: 20px;
        right: 20px;
        background: white;
        padding: 0.75rem 1rem;
        border-radius: var(--radius-md);
        box-shadow: var(--shadow-lg);
        z-index: 1070;
        transform: translateX(100%);
        transition: transform 0.3s ease;
        font-size: 0.875rem;
      }
      
      .autosave-indicator.show {
        transform: translateX(0);
      }
      
      @media (max-width: 768px) {
        .wizard-steps {
          flex-direction: column;
          gap: 1rem;
        }
        
        .wizard-step-indicator {
          flex: none;
        }
        
        .wizard-actions {
          flex-direction: column;
          gap: 1rem;
        }
        
        .file-upload-ui {
          padding: 1rem;
        }
      }
    `;
    document.head.appendChild(style);
  }

  addFileUploadStyles() {
    if (document.querySelector('#file-upload-styles')) return;

    const style = document.createElement('style'); 
    style.id = 'file-upload-styles';
    style.textContent = `
      .file-upload-ui {
        border: 2px dashed var(--border-light);
        border-radius: var(--radius-lg);
        transition: all 0.3s ease;
      }
      
      .upload-area {
        padding: 3rem 2rem;
        cursor: pointer;
        border-radius: var(--radius-md);
        transition: all 0.3s ease;
      }
      
      .upload-area:hover,
      .upload-area.drag-over {
        background: var(--primary-50);
        border-color: var(--primary-300);
      }
      
      .upload-area:focus {
        outline: 2px solid var(--primary-500);
        outline-offset: 2px;
      }
      
      .upload-icon {
        margin-bottom: 1rem;
      }
      
      .upload-text h5 {
        color: var(--text-primary);
        margin-bottom: 0.5rem;
      }
      
      .uploaded-files {
        margin-top: 1rem;
      }
      
      .uploaded-file-item {
        display: flex;
        align-items: center;
        justify-content: space-between;
        padding: 1rem;
        margin: 0.5rem 0;
        background: var(--surface-light);
        border-radius: var(--radius-md);
        border: 1px solid var(--border-light);
        transition: all 0.3s ease;
      }
      
      .uploaded-file-item:hover {
        background: var(--surface-hover);
      }
      
      .uploaded-file-item.upload-complete {
        background: var(--success-50);
        border-color: var(--success-200);
      }
      
      .file-info {
        display: flex;
        align-items: center;
        flex: 1;
      }
      
      .file-details {
        margin-left: 1rem;
      }
      
      .file-name {
        font-weight: 500;
        color: var(--text-primary);
        margin-bottom: 0.25rem;
      }
      
      .file-size {
        font-size: 0.75rem;
        color: var(--text-muted);
      }
    `;
    document.head.appendChild(style);
  }

  // Utility methods
  showWizardError(message) {
    if (window.modernTheme) {
      window.modernTheme.showToast(message, 'danger');
    } else {
      alert(message);
    }
  }

  showUploadError(message) {
    if (window.modernTheme) {
      window.modernTheme.showToast(message, 'danger');
    } else {
      alert(message);
    }
  }

  submitWizardForm(wizard) {
    const form = wizard.querySelector('form') || wizard.closest('form');
    if (form) {
      form.submit();
    }
  }

  announceStepChange(wizard, direction) {
    const wizardData = this.wizards.get(wizard);
    const stepTitle = wizardData.steps[wizardData.currentStep].getAttribute('data-title') || 
                     `Step ${wizardData.currentStep + 1}`;
    
    const announcement = document.createElement('div');
    announcement.setAttribute('aria-live', 'polite');
    announcement.setAttribute('aria-atomic', 'true');
    announcement.className = 'sr-only';
    announcement.textContent = `Moved to ${direction} step: ${stepTitle}`;
    document.body.appendChild(announcement);
    
    setTimeout(() => {
      document.body.removeChild(announcement);
    }, 1000);
  }
}

// Initialize form manager
document.addEventListener('DOMContentLoaded', () => {
  window.formManager = new FormManager();
});

// Export for use in other scripts
window.FormManager = FormManager;