// ניהול פתקים
class NotesApp {
    constructor() {
        this.notes = this.loadNotes();
        this.editingNoteId = null;
        this.initializeElements();
        this.attachEventListeners();
        this.renderNotes();
    }

    initializeElements() {
        this.modal = document.getElementById('noteModal');
        this.addNoteBtn = document.getElementById('addNoteBtn');
        this.closeBtn = document.querySelector('.close');
        this.noteForm = document.getElementById('noteForm');
        this.noteTitleInput = document.getElementById('noteTitle');
        this.noteContentInput = document.getElementById('noteContent');
        this.notesContainer = document.getElementById('notesContainer');
        this.searchInput = document.getElementById('searchInput');
        this.emptyState = document.getElementById('emptyState');
        this.modalTitle = document.getElementById('modalTitle');
        this.cancelBtn = document.getElementById('cancelBtn');
    }

    attachEventListeners() {
        this.addNoteBtn.addEventListener('click', () => this.openModal());
        this.closeBtn.addEventListener('click', () => this.closeModal());
        this.cancelBtn.addEventListener('click', () => this.closeModal());
        this.noteForm.addEventListener('submit', (e) => this.saveNote(e));
        this.searchInput.addEventListener('input', (e) => this.searchNotes(e.target.value));

        window.addEventListener('click', (e) => {
            if (e.target === this.modal) {
                this.closeModal();
            }
        });
    }

    openModal(note = null) {
        this.modal.style.display = 'block';

        if (note) {
            this.editingNoteId = note.id;
            this.modalTitle.textContent = 'עריכת פתק';
            this.noteTitleInput.value = note.title;
            this.noteContentInput.value = note.content;
        } else {
            this.editingNoteId = null;
            this.modalTitle.textContent = 'פתק חדש';
            this.noteForm.reset();
        }

        this.noteTitleInput.focus();
    }

    closeModal() {
        this.modal.style.display = 'none';
        this.noteForm.reset();
        this.editingNoteId = null;
    }

    saveNote(e) {
        e.preventDefault();

        const title = this.noteTitleInput.value.trim();
        const content = this.noteContentInput.value.trim();

        if (!title || !content) {
            alert('נא למלא את כל השדות');
            return;
        }

        if (this.editingNoteId) {
            // עדכון פתק קיים
            const noteIndex = this.notes.findIndex(n => n.id === this.editingNoteId);
            if (noteIndex !== -1) {
                this.notes[noteIndex] = {
                    ...this.notes[noteIndex],
                    title,
                    content,
                    updatedAt: new Date().toISOString()
                };
            }
        } else {
            // יצירת פתק חדש
            const newNote = {
                id: Date.now(),
                title,
                content,
                createdAt: new Date().toISOString(),
                updatedAt: new Date().toISOString()
            };
            this.notes.unshift(newNote);
        }

        this.saveNotesToStorage();
        this.renderNotes();
        this.closeModal();
    }

    deleteNote(id) {
        if (confirm('האם אתה בטוח שברצונך למחוק את הפתק?')) {
            this.notes = this.notes.filter(note => note.id !== id);
            this.saveNotesToStorage();
            this.renderNotes();
        }
    }

    searchNotes(query) {
        const filteredNotes = this.notes.filter(note =>
            note.title.toLowerCase().includes(query.toLowerCase()) ||
            note.content.toLowerCase().includes(query.toLowerCase())
        );
        this.renderNotes(filteredNotes);
    }

    renderNotes(notesToRender = this.notes) {
        this.notesContainer.innerHTML = '';

        if (notesToRender.length === 0) {
            this.emptyState.classList.add('show');
            return;
        }

        this.emptyState.classList.remove('show');

        notesToRender.forEach(note => {
            const noteCard = this.createNoteCard(note);
            this.notesContainer.appendChild(noteCard);
        });
    }

    createNoteCard(note) {
        const card = document.createElement('div');
        card.className = 'note-card';

        const date = new Date(note.updatedAt);
        const formattedDate = date.toLocaleDateString('he-IL', {
            year: 'numeric',
            month: 'long',
            day: 'numeric',
            hour: '2-digit',
            minute: '2-digit'
        });

        card.innerHTML = `
            <div class="note-date">${formattedDate}</div>
            <h3>${this.escapeHtml(note.title)}</h3>
            <p>${this.escapeHtml(note.content)}</p>
            <div class="note-actions">
                <button class="btn-edit" data-id="${note.id}">✏️ ערוך</button>
                <button class="btn-delete" data-id="${note.id}">🗑️ מחק</button>
            </div>
        `;

        // הוספת event listeners לכפתורים
        const editBtn = card.querySelector('.btn-edit');
        const deleteBtn = card.querySelector('.btn-delete');

        editBtn.addEventListener('click', (e) => {
            e.stopPropagation();
            this.openModal(note);
        });

        deleteBtn.addEventListener('click', (e) => {
            e.stopPropagation();
            this.deleteNote(note.id);
        });

        return card;
    }

    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }

    saveNotesToStorage() {
        localStorage.setItem('notes', JSON.stringify(this.notes));
    }

    loadNotes() {
        const savedNotes = localStorage.getItem('notes');
        return savedNotes ? JSON.parse(savedNotes) : [];
    }
}

// אתחול האפליקציה
document.addEventListener('DOMContentLoaded', () => {
    new NotesApp();
});
