const input = document.querySelector('#search');
const cards = [...document.querySelectorAll('.article-card')];
input?.addEventListener('input', () => {
  const query = input.value.trim().toLocaleLowerCase('ja');
  cards.forEach(card => {
    card.hidden = query.length > 0 && !card.dataset.search.toLocaleLowerCase('ja').includes(query);
  });
});

