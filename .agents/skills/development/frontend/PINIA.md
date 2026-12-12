# Модуль: Pinia

- Стор — на домен (`useNotesStore`), не `useAppStore`/`useLoadingStore`.
- State и getters — `storeToRefs(useNotesStore())`, экшены — напрямую.
