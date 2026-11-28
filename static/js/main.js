// Ждем, пока загрузится весь HTML
document.addEventListener('DOMContentLoaded', function() {
    
    // === 1. ЖИВОЙ ПОИСК НА ГЛАВНОЙ СТРАНИЦЕ ===
    const searchInput = document.getElementById('searchInput');
    const vacancyItems = document.querySelectorAll('.vacancy-item');

    if (searchInput) {
        searchInput.addEventListener('input', function(e) {
            const searchText = e.target.value.toLowerCase().trim();

            vacancyItems.forEach(function(item) {
                const title = item.getAttribute('data-title');
                
                if (title.includes(searchText)) {
                    item.style.display = 'flex';
                } else {
                    item.style.display = 'none';
                }
            });
        });
    }

    // === 2. ПРОВЕРКА ПАРОЛЕЙ НА ФОРМЕ РЕГИСТРАЦИИ ===
    const regForm = document.getElementById('reg-form');
    if (regForm) {
        regForm.addEventListener('submit', function(e) {
            const p1 = document.querySelector('#password').value;
            const p2 = document.querySelector('#confirm').value;
            
            if (p1 !== p2) {
                e.preventDefault(); // Останавливаем отправку формы
                alert('Пароли не совпадают!');
            }
        });
    }
});