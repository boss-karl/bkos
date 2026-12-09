(() => {
  const gallery = document.querySelector('.gallery');
  const filters = document.querySelectorAll('[data-filter]');
  const lightbox = document.querySelector('#imageLightbox');
  const categoryNames = {
    portrait: 'Portrait',
    editorial: 'Editorial',
    brand: 'Brand'
  };
  const templates = new Map(
    Array.from(gallery.querySelectorAll('.project'), card => [
      card.dataset.category,
      card
    ])
  );
  let portfolioImages = {};

  function selectedFilter() {
    return document.querySelector('[data-filter].active')?.dataset.filter || 'all';
  }

  function renderGallery(filter = 'all') {
    gallery.classList.toggle('category-history', filter !== 'all');
    gallery.replaceChildren();

    const categories = filter === 'all' ? Object.keys(categoryNames) : [filter];
    categories.forEach(category => {
      const template = templates.get(category);
      if (!template) return;

      const history = portfolioImages.history?.[category] || [];
      const sources = filter === 'all'
        ? [history[0] || { src: portfolioImages[category] }]
        : history.length ? history : [{ src: portfolioImages[category] }];

      sources.filter(item => item?.src).slice(0, 5).forEach((item, index) => {
        const card = template.cloneNode(true);
        const image = card.querySelector('img');
        const defaultCaption = index === 0
          ? template.querySelector('h3').textContent
          : `${categoryNames[category]} · Previous ${index}`;
        const caption = item.caption?.trim() || defaultCaption;

        image.removeAttribute('data-category-image');
        image.src = item.src;
        image.loading = 'lazy';
        image.alt = caption;
        image.style.objectPosition = `50% ${item.focus || 35}%`;
        card.querySelector('h3').textContent = caption;
        card.querySelector('small').textContent = index === 0
          ? `${category.toUpperCase()} / CURRENT`
          : `${category.toUpperCase()} / PREVIOUS ${index}`;
        gallery.append(card);
      });
    });
  }

  async function loadImages() {
    const response = await fetch('/api/images');
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || 'Could not load portfolio images.');
    portfolioImages = data;
    renderGallery(selectedFilter());
  }

  filters.forEach(button => button.addEventListener('click', () => {
    setTimeout(() => renderGallery(button.dataset.filter), 0);
  }));

  document.addEventListener('input', event => {
    const focus = event.target.closest('[data-image-focus]');
    if (!focus) return;
    focus.closest('.image-focus').querySelector('.image-focus-value').textContent = `${focus.value}%`;
  });

  document.addEventListener('change', async event => {
    const input = event.target.closest('[data-image-upload]');
    if (!input) return;
    event.stopImmediatePropagation();

    const file = input.files[0];
    if (!file) return;

    const uploadCard = input.closest('.image-upload');
    const captionInput = uploadCard.querySelector(`[data-image-caption="${input.dataset.imageUpload}"]`);
    const focusInput = uploadCard.querySelector(`[data-image-focus="${input.dataset.imageUpload}"]`);
    const status = uploadCard.querySelector('[data-upload-status]');
    const caption = captionInput.value.trim();
    if (!caption) {
      status.textContent = 'Add a caption before uploading this image.';
      captionInput.focus();
      input.value = '';
      return;
    }
    if (file.size > 8 * 1024 * 1024) {
      status.textContent = 'Choose an image up to 8 MB.';
      input.value = '';
      return;
    }

    input.disabled = true;
    status.textContent = 'Uploading…';
    try {
      const image = await new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(reader.result);
        reader.onerror = () => reject(new Error('Could not read the selected image.'));
        reader.readAsDataURL(file);
      });
      if (typeof image !== 'string') throw new Error('Could not read the selected image.');

      const response = await fetch(`/api/images/${input.dataset.imageUpload}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ image, caption, focus: Number(focusInput.value) })
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || 'Image upload failed.');

      await loadImages();
      status.textContent = 'Image updated. Its caption and crop are saved.';
      captionInput.value = '';
    } catch (error) {
      status.textContent = error.message;
    } finally {
      input.disabled = false;
      input.value = '';
    }
  }, true);

  document.addEventListener('click', event => {
    const image = event.target.closest('img');
    if (!image || image.closest('#imageLightbox')) return;

    const caption = image.closest('.project')?.querySelector('h3')?.textContent
      || image.closest('.hero-image')?.querySelector('.image-note')?.textContent
      || image.alt;
    lightbox.querySelector('.lightbox-image').src = image.currentSrc || image.src;
    lightbox.querySelector('.lightbox-image').alt = caption;
    lightbox.querySelector('.lightbox-caption').textContent = caption;
    lightbox.showModal();
  });

  lightbox.querySelector('.lightbox-close').addEventListener('click', () => lightbox.close());
  lightbox.addEventListener('click', event => {
    if (event.target === lightbox) lightbox.close();
  });

  loadImages().catch(error => console.error('Could not load portfolio image history:', error));
})();
