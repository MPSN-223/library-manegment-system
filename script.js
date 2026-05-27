const API = "http://localhost:5000/api";

// 👤 Track current user role (admin/student)
let currentUserRole = null;

/* =====================================================
   LOGIN
===================================================== */
document.getElementById("login-btn").addEventListener("click", async () => {
    const username = document.getElementById("login-username").value.trim();
    const password = document.getElementById("login-password").value.trim();

    try {
        const res = await fetch(`${API}/login`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ username, password })
        });

        let data;
        try {
            data = await res.json();
        } catch (e) {
            throw new Error("Invalid server response");
        }

        if (!res.ok) {
            document.getElementById("login-error").innerText = data.error || "Login failed";
            return;
        }

        currentUserRole = data.role;
        document.getElementById("login-page").style.display = "none";
        document.getElementById("app").style.display = "block";
        initApp();
    } catch (error) {
        console.error("Login error:", error);
        document.getElementById("login-error").innerText = "Network error. Please try again.";
    }
});

/* =====================================================
   LOGOUT
===================================================== */
document.getElementById("logout-btn").onclick = () => location.reload();

/* =====================================================
   INIT - LOAD BOTH INDIVIDUAL COPIES + QUANTITY METRICS
===================================================== */
function initApp() {
    setupNavigation();
    showSection("dashboard-section");
    loadDashboard();
    loadBooksWithQuantities(); // ✅ KEY: Loads copies WITH quantity data
    setupStatsAutoRefresh();
}

/* =====================================================
   AUTO-REFRESH STATS
===================================================== */
function setupStatsAutoRefresh() {
    setInterval(updateStatsBadges, 30000);
}

/* =====================================================
   UPDATE STATS BADGES
===================================================== */
async function updateStatsBadges() {
    try {
        const res = await fetch(`${API}/stats`);
        if (!res.ok) return;
        const s = await res.json();

        // Update dashboard
        if (document.getElementById("distinct-titles")) {
            document.getElementById("distinct-titles").textContent = s.distinct_titles || 0;
            document.getElementById("total-copies").textContent = s.total_books || 0;
            document.getElementById("total-members").textContent = s.total_members || 0;
            document.getElementById("borrowed-copies").textContent = s.borrowed_books || 0;
            document.getElementById("available-copies").textContent = s.available_books || 0;
        } else {
            document.getElementById("total-books").textContent = s.total_books || 0;
            document.getElementById("borrowed-books").textContent = s.borrowed_books || 0;
            document.getElementById("available-books").textContent = s.available_books || 0;
            document.getElementById("total-members").textContent = s.total_members || 0;
        }

        // Update inventory summary
        if (document.getElementById("summary-distinct-titles")) {
            document.getElementById("summary-distinct-titles").textContent = s.distinct_titles || 0;
            document.getElementById("summary-total-copies").textContent = s.total_books || 0;
            document.getElementById("summary-available-copies").textContent = s.available_books || 0;
            document.getElementById("summary-borrowed-copies").textContent = s.borrowed_books || 0;
        }
    } catch (error) {
        console.error("Stats badge update error:", error);
    }
}

/* =====================================================
   NAVIGATION
===================================================== */
function setupNavigation() {
    document.querySelectorAll(".nav-link").forEach(link => {
        link.addEventListener("click", e => {
            e.preventDefault();
            document.querySelectorAll(".nav-link").forEach(l => l.classList.remove("active"));
            link.classList.add("active");

            const section = link.dataset.section;
            showSection(section);

            if (section === "dashboard-section") loadDashboard();
            if (section === "books-section") loadBooksWithQuantities(); // ✅ LOADS QUANTITIES + BORROW BUTTONS
            if (section === "members-section") loadMembers();
            if (section === "transactions-section") loadTransactions();
        });
    });
}

/* =====================================================
   SHOW / HIDE
===================================================== */
function showSection(id) {
    document.querySelectorAll(".section").forEach(sec => sec.style.display = "none");
    document.getElementById(id).style.display = "block";
}

/* =====================================================
   DASHBOARD
===================================================== */
async function loadDashboard() {
    try {
        const res = await fetch(`${API}/stats`);
        if (!res.ok) throw new Error("Failed to load stats");
        const s = await res.json();

        if (document.getElementById("distinct-titles")) {
            document.getElementById("distinct-titles").textContent = s.distinct_titles || 0;
            document.getElementById("total-copies").textContent = s.total_books || 0;
            document.getElementById("total-members").textContent = s.total_members || 0;
            document.getElementById("borrowed-copies").textContent = s.borrowed_books || 0;
            document.getElementById("available-copies").textContent = s.available_books || 0;
        } else {
            document.getElementById("total-books").textContent = s.total_books || 0;
            document.getElementById("borrowed-books").textContent = s.borrowed_books || 0;
            document.getElementById("available-books").textContent = s.available_books || 0;
            document.getElementById("total-members").textContent = s.total_members || 0;
        }

        updateStatsBadges();
    } catch (error) {
        console.error("Dashboard load error:", error);
    }
}

/* =====================================================
   ✅ CRITICAL FIX: LOAD BOOKS WITH QUANTITY METRICS PER TITLE
   - Shows individual copies (with borrow buttons)
   - Adds quantity badges to Title column for each title
   - Fixes 6-header vs 7-column mismatch
===================================================== */
async function loadBooksWithQuantities() {
    try {
        // Get individual copies (for borrow buttons)
        const booksRes = await fetch(`${API}/books-with-return`);
        if (!booksRes.ok) throw new Error("Failed to load books");
        const books = await booksRes.json();

        // Get aggregated quantities per title
        const aggRes = await fetch(`${API}/books/aggregated`);
        const aggMap = {};
        if (aggRes.ok) {
            const aggregated = await aggRes.json();
            aggregated.forEach(item => {
                const key = `${item.title}|${item.author}`;
                aggMap[key] = {
                    available: item.available_copies,
                    borrowed: item.borrowed_copies,
                    total: item.total_copies
                };
            });
        }

        renderBooksWithQuantities(books, aggMap);
        updateStatsBadges();
    } catch (error) {
        console.error("Books load error:", error);
        // Fallback to basic view
        loadBooks();
    }
}

/* =====================================================
   SEARCH BOOKS (WITH QUANTITY BADGES)
===================================================== */
async function searchBooks() {
    const q = document.getElementById("book-search-input").value.trim();
    if (q === "") {
        loadBooksWithQuantities();
        return;
    }

    try {
        const res = await fetch(`${API}/books/search?q=${encodeURIComponent(q)}`);
        if (!res.ok) throw new Error("Search failed");
        const books = await res.json();
        
        // Minimal quantity mapping for search results
        const aggMap = {};
        books.forEach(b => {
            const key = `${b.title}|${b.author}`;
            if (!aggMap[key]) aggMap[key] = {available:0, borrowed:0, total:0};
            aggMap[key].total++;
            if (b.status === "available") aggMap[key].available++;
            if (b.status === "borrowed") aggMap[key].borrowed++;
        });

        renderBooksWithQuantities(books, aggMap);
    } catch (error) {
        console.error("Search error:", error);
    }
}

/* =====================================================
   ✅ RENDER BOOKS WITH QUANTITY BADGES IN TITLE COLUMN
   - 7 columns matching updated HTML headers
   - Quantity badges appear ONCE per title group (first occurrence)
   - Borrow buttons on EVERY physical copy
===================================================== */
function renderBooksWithQuantities(books, aggMap = {}) {
    const tbody = document.querySelector("#books-table tbody");
    tbody.innerHTML = "";

    if (books.length === 0) {
        tbody.innerHTML = `<tr><td colspan="7">No books found</td></tr>`;
        return;
    }

    // Track which titles we've already shown quantity badges for
    const shownTitles = new Set();
    
    books.forEach(b => {
        // Generate quantity badges (only show for first occurrence of title)
        let quantityBadges = '';
        const titleKey = `${b.title}|${b.author}`;
        if (aggMap[titleKey] && !shownTitles.has(titleKey)) {
            const q = aggMap[titleKey];
            quantityBadges = `
                <div class="title-quantity-badges">
                    <span class="quantity-badge status-available">${q.available} avail</span>
                    <span class="quantity-badge status-borrowed">${q.borrowed} bor</span>
                    <span class="quantity-badge total-copies">${q.total} total</span>
                </div>
            `;
            shownTitles.add(titleKey);
        }

        // ✅ BORROW/RETURN BUTTONS PRESERVED FOR EVERY COPY
        let actionBtn = b.status === "available"
            ? `<button class="btn btn-sm btn-success" onclick="openBorrow('${b._id}')"><i class="fas fa-book"></i> Borrow</button>`
            : `<button class="btn btn-sm btn-info" onclick="returnBook('${b._id}')"><i class="fas fa-undo"></i> Return</button>`;

        if (currentUserRole === "admin") {
            actionBtn += ` <button class="btn btn-sm btn-danger" onclick="deleteBook('${b._id}', '${b.title.replace(/'/g, "\\'")}')"><i class="fas fa-trash"></i> Delete</button>`;
        }

        // Show due date for borrowed books, return date otherwise
        const displayDate = b.status === "borrowed" ? (b.due_date || "—") : (b.return_date || "—");

        tbody.innerHTML += `
            <tr>
                <td>${b.book_id || '—'}</td>
                <td>
                    <div class="book-title">${b.title}</div>
                    ${quantityBadges}
                </td>
                <td>${b.author}</td>
                <td>${b.genre || '—'}</td>
                <td><span class="status ${b.status}">${b.status}</span></td>
                <td>${displayDate}</td>
                <td>${actionBtn}</td>
            </tr>
        `;
    });
}

/* =====================================================
   LEGACY: Basic books load (fallback)
===================================================== */
async function loadBooks() {
    try {
        const res = await fetch(`${API}/books-with-return`);
        if (!res.ok) throw new Error("Failed to load books");
        const books = await res.json();
        renderLegacyBooks(books);
    } catch (error) {
        console.error("Books load error:", error);
    }
}

function renderLegacyBooks(books) {
    const tbody = document.querySelector("#books-table tbody");
    tbody.innerHTML = "";

    if (books.length === 0) {
        tbody.innerHTML = `<tr><td colspan="7">No books found</td></tr>`;
        return;
    }

    books.forEach(b => {
        let actionBtn = b.status === "available"
            ? `<button class="btn btn-sm btn-success" onclick="openBorrow('${b._id}')">Borrow</button>`
            : `<button class="btn btn-sm btn-info" onclick="returnBook('${b._id}')">Return</button>`;

        if (currentUserRole === "admin") {
            actionBtn += ` <button class="btn btn-sm btn-danger" onclick="deleteBook('${b._id}', '${b.title.replace(/'/g, "\\'")}')">Delete</button>`;
        }

        const displayDate = b.status === "borrowed" ? (b.due_date || "—") : (b.return_date || "—");

        tbody.innerHTML += `
            <tr>
                <td>${b.book_id || '—'}</td>
                <td>${b.title}</td>
                <td>${b.author}</td>
                <td>${b.genre || '—'}</td>
                <td><span class="status ${b.status}">${b.status}</span></td>
                <td>${displayDate}</td>
                <td>${actionBtn}</td>
            </tr>
        `;
    });
}

/* =====================================================
   DELETE BOOK
===================================================== */
async function deleteBook(bookId, title) {
    if (!confirm(`Are you sure you want to delete this copy of "${title}"?`)) return;

    try {
        const res = await fetch(`${API}/books/${bookId}`, { method: "DELETE" });
        const msg = res.ok 
            ? "Book copy deleted successfully!" 
            : (await res.json()).error || "Failed to delete book";
        
        alert(msg);
        if (res.ok) loadBooksWithQuantities();
    } catch (error) {
        console.error("Delete book error:", error);
        alert("Network error. Could not delete book.");
    }
}

/* =====================================================
   ADD BOOK
===================================================== */
document.getElementById("add-book-btn").onclick = () => {
    document.getElementById("add-book-modal").style.display = "flex";
};

document.getElementById("add-book-form").onsubmit = async e => {
    e.preventDefault();
    try {
        const res = await fetch(`${API}/books`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                title: document.getElementById("book-title").value,
                author: document.getElementById("book-author").value,
                genre: document.getElementById("book-genre").value,
                isbn: document.getElementById("book-isbn").value
            })
        });

        if (!res.ok) {
            const err = await res.json();
            throw new Error(err.error || "Failed to add book");
        }

        e.target.reset();
        document.getElementById("add-book-modal").style.display = "none";
        loadBooksWithQuantities(); // ✅ Refresh with quantities
    } catch (error) {
        console.error("Add book error:", error);
        alert("Error: " + error.message);
    }
};

/* =====================================================
   BORROW — FULLY RESTORED & WORKING
===================================================== */
function openBorrow(id) {
    document.getElementById("book-id").value = id;
    
    // Auto-set due date to 14 days from today
    const due = new Date();
    due.setDate(due.getDate() + 14);
    document.getElementById("due-date").value = due.toISOString().split('T')[0];

    document.getElementById("borrow-book-modal").style.display = "flex";
}

document.getElementById("borrow-book-form").onsubmit = async e => {
    e.preventDefault();
    const { value: memberIdVal } = document.getElementById("member-id");
    const { value: bookIdVal } = document.getElementById("book-id");
    const { value: dueDateVal } = document.getElementById("due-date");

    if (isNaN(memberIdVal)) return alert("Member ID must be a number");

    try {
        const res = await fetch(`${API}/borrow`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ member_id: +memberIdVal, book_id: bookIdVal, due_date: dueDateVal })
        });

        if (!res.ok) {
            const err = await res.json();
            throw new Error(err.error || "Failed to borrow book");
        }

        document.getElementById("borrow-book-modal").style.display = "none";
        loadBooksWithQuantities(); // ✅ Refresh table with updated status
    } catch (error) {
        console.error("Borrow error:", error);
        alert("Error: " + error.message);
    }
};

/* =====================================================
   RETURN — FULLY RESTORED & WORKING
===================================================== */
async function returnBook(id) {
    try {
        const res = await fetch(`${API}/return/${id}`, { method: "POST" });
        if (!res.ok) {
            const err = await res.json();
            throw new Error(err.error || "Failed to return book");
        }

        const data = await res.json();
        if (data.fine > 0) {
            alert(`Late by ${data.late_days} days\nFine: ₹${data.fine}`);
        } else {
            alert("Book returned successfully");
        }
        loadBooksWithQuantities(); // ✅ Refresh table
    } catch (error) {
        console.error("Return error:", error);
        alert("Error: " + error.message);
    }
}

/* =====================================================
   MEMBERS & TRANSACTIONS (UNCHANGED)
===================================================== */
async function loadMembers() {
    try {
        const res = await fetch(`${API}/members`);
        if (!res.ok) throw new Error("Failed to load members");
        const members = await res.json();

        const tbody = document.querySelector("#members-table tbody");
        tbody.innerHTML = members.length === 0 
            ? `<tr><td colspan="5">No members found</td></tr>`
            : members.map(m => `
                <tr>
                    <td>${m.member_id}</td>
                    <td>${m.name}</td>
                    <td>${m.email}</td>
                    <td>${m.phone}</td>
                    <td>${currentUserRole === "admin" 
                        ? `<button class="btn btn-sm btn-danger" onclick="deleteMember('${m._id}', '${m.name.replace(/'/g, "\\'")}')">Delete</button>` 
                        : ""}</td>
                </tr>
            `).join('');
    } catch (error) {
        console.error("Members load error:", error);
    }
}

async function deleteMember(memberId, name) {
    if (!confirm(`Delete member "${name}"?`)) return;
    try {
        const res = await fetch(`${API}/members/${memberId}`, { method: "DELETE" });
        alert(res.ok ? "Member deleted successfully!" : (await res.json()).error || "Failed to delete member");
        if (res.ok) loadMembers();
    } catch (error) {
        console.error("Delete member error:", error);
        alert("Network error");
    }
}

document.getElementById("add-member-btn").onclick = () => {
    document.getElementById("add-member-modal").style.display = "flex";
};

document.getElementById("add-member-form").onsubmit = async e => {
    e.preventDefault();
    try {
        const res = await fetch(`${API}/members`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                name: document.getElementById("member-name").value,
                email: document.getElementById("member-email").value,
                phone: document.getElementById("member-phone").value
            })
        });
        if (!res.ok) throw new Error((await res.json()).error || "Failed to add member");
        e.target.reset();
        document.getElementById("add-member-modal").style.display = "none";
        loadMembers();
    } catch (error) {
        console.error("Add member error:", error);
        alert("Error: " + error.message);
    }
};

async function loadTransactions() {
    try {
        const res = await fetch(`${API}/transactions`);
        if (!res.ok) throw new Error("Failed to load transactions");
        const txns = await res.json();
        document.querySelector("#transactions-table tbody").innerHTML = txns.map(t => `
            <tr>
                <td>${t.book_id}</td>
                <td>${t.member_id}</td>
                <td>${t.borrow_date}</td>
                <td>${t.return_date || "-"}</td>
                <td>₹${t.fine || 0}</td>
            </tr>
        `).join('');
    } catch (error) {
        console.error("Transactions load error:", error);
    }
}

/* =====================================================
   MODALS CLOSE
===================================================== */
document.querySelectorAll(".close-modal").forEach(btn => {
    btn.onclick = () => document.querySelectorAll(".modal").forEach(m => m.style.display = "none");
});

window.onclick = e => {
    document.querySelectorAll(".modal").forEach(modal => {
        if (e.target === modal) modal.style.display = "none";
    });
};