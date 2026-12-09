(() => {
  const dialog = document.querySelector('#studioLogin');
  const form = document.querySelector('#studioLoginForm');
  const error = document.querySelector('#studioLoginError');
  const submit = document.querySelector('#studioLoginSubmit');

  function openLogin() {
    form.reset();
    error.textContent = '';
    dialog.showModal();
    dialog.querySelector('#adminUsername').focus();
  }

  document.querySelector('#dashboardBtn').onclick = openLogin;
  document.querySelector('#viewRequest').onclick = () => {
    document.querySelector('#booking').close();
    openLogin();
  };
  document.querySelector('#cancelStudioLogin').onclick = () => dialog.close();

  form.addEventListener('submit', async event => {
    event.preventDefault();
    error.textContent = '';
    submit.disabled = true;
    try {
      const response = await fetch('/api/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          username: form.elements.username.value,
          password: form.elements.password.value
        })
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || 'Sign-in failed.');
      dialog.close();
      await window.dashboard();
    } catch (reason) {
      error.textContent = reason.message;
      form.elements.password.value = '';
      form.elements.password.focus();
    } finally {
      submit.disabled = false;
    }
  });
})();
