/* ============================================================
   College Predictor — app.js
   Features: JoSAA + CSAB platform switching, Choices.js,
             Card+List view, live search, sort order toggle,
             active filter pills, smart pagination
   ============================================================ */

document.addEventListener('DOMContentLoaded', () => {

    // ── DOM Refs ────────────────────────────────────────────────
    const form         = document.getElementById('predictor-form');
    const rankInput    = document.getElementById('rank');
    const predictBtn   = document.getElementById('predict-btn');
    const btnText      = document.getElementById('btn-text');
    const btnLoader    = document.getElementById('btn-loader');
    const resetBtn     = document.getElementById('reset-btn');

    const resultsGrid  = document.getElementById('results-grid');
    const resultsCount = document.getElementById('results-count');
    const filterPills  = document.getElementById('active-filters-pills');
    const searchInput  = document.getElementById('search-results');
    const clearSearch  = document.getElementById('clear-search');

    const sortBySelect = document.getElementById('sort_by');
    const orderBtns    = document.querySelectorAll('.toggle-btn');

    const viewCards    = document.getElementById('view-cards');
    const viewList     = document.getElementById('view-list');

    const paginationControls = document.getElementById('pagination-controls');
    const prevBtn      = document.getElementById('prev-page');
    const nextBtn      = document.getElementById('next-page');
    const firstBtn     = document.getElementById('first-page');
    const lastBtn      = document.getElementById('last-page');
    const pageNumbers  = document.getElementById('page-numbers');

    // Platform switcher
    const platformTabs = document.querySelectorAll('.platform-tab');
    const platformBadge = document.getElementById('active-platform-badge');

    // ── State ────────────────────────────────────────────────────
    let currentPage    = 1;
    let totalPages     = 1;
    let totalResults   = 0;
    let sortOrder      = 'asc';
    let viewMode       = 'cards';     // 'cards' | 'list'
    let isFetching     = false;
    let allCards       = [];          // store card elements for live search
    let activePlatform = 'josaa';     // 'josaa' | 'csab'
    const choicesMap   = {};

    // ── API Endpoints per platform ──────────────────────────────
    const API = {
        josaa: { filters: '/api/filters',      predict: '/api/predict' },
        csab:  { filters: '/api/csab/filters',  predict: '/api/csab/predict' }
    };

    // ── Platform Switcher ───────────────────────────────────────
    platformTabs.forEach(tab => {
        tab.addEventListener('click', () => {
            const platform = tab.dataset.platform;
            if (platform === activePlatform) return;
            
            activePlatform = platform;
            
            // Update tab UI
            platformTabs.forEach(t => t.classList.remove('active'));
            tab.classList.add('active');

            // Update body theme class
            if (platform === 'csab') {
                document.body.classList.add('csab-mode');
            } else {
                document.body.classList.remove('csab-mode');
            }

            // Update badge
            platformBadge.textContent = platform.toUpperCase();

            // Flash transition animation
            document.body.classList.add('theme-transitioning');
            setTimeout(() => document.body.classList.remove('theme-transitioning'), 300);

            // Destroy existing Choices and reload filters
            destroyAllChoices();
            fetchFilters();
            
            // Reset results
            resetResults();
        });
    });

    // ── Choices.js Init ─────────────────────────────────────────
    function initChoice(id, options, defaultSelected = []) {
        const el = document.getElementById(id);
        if (!el) return;
        choicesMap[id] = new Choices(el, {
            removeItemButton: true,
            searchEnabled: true,
            searchPlaceholderValue: 'Search…',
            placeholder: true,
            placeholderValue: 'Any',
            itemSelectText: '',
            choices: options.map(opt => ({
                value: String(opt),
                label: String(opt),
                selected: defaultSelected.map(String).includes(String(opt))
            }))
        });
    }

    function destroyAllChoices() {
        Object.keys(choicesMap).forEach(id => {
            if (choicesMap[id]) {
                choicesMap[id].destroy();
                delete choicesMap[id];
            }
            // Clear leftover <option> elements so re-init doesn't create duplicates
            const el = document.getElementById(id);
            if (el) el.innerHTML = '';
        });
    }

    function getChoiceValues(id) {
        return choicesMap[id] ? choicesMap[id].getValue(true).map(String) : [];
    }

    // ── Fetch Filters ────────────────────────────────────────────
    async function fetchFilters() {
        try {
            const endpoint = API[activePlatform].filters;
            const res  = await fetch(endpoint);
            const data = await res.json();

            const defaultYears = activePlatform === 'josaa' ? [] : [];
            initChoice('seat_types',      data.seat_types,      ['OPEN']);
            initChoice('genders',         data.genders,         ['Gender-Neutral']);
            initChoice('institute_types', data.institute_types, []);
            initChoice('quotas',          data.quotas,          []);
            initChoice('years',           data.years,           defaultYears);
            initChoice('rounds',          data.rounds,          []);
        } catch (err) {
            console.error('Filters load failed:', err);
        }
    }

    // ── Fetch Stats (hero section) ───────────────────────────────
    async function fetchStats() {
        try {
            const res = await fetch('/api/stats');
            const data = await res.json();
            
            const totalRecords = data.josaa_records + data.csab_records;
            document.getElementById('stat-records').textContent = 
                totalRecords > 1000 ? Math.round(totalRecords / 1000) + 'K+' : totalRecords.toLocaleString();
            document.getElementById('stat-josaa').textContent = 
                data.josaa_records > 1000 ? Math.round(data.josaa_records / 1000) + 'K+' : data.josaa_records.toLocaleString();
            document.getElementById('stat-csab').textContent = 
                data.csab_records > 1000 ? Math.round(data.csab_records / 1000) + 'K+' : data.csab_records.toLocaleString();
        } catch (err) {
            console.error('Stats load failed:', err);
        }
    }

    // ── Sort Order Toggle ────────────────────────────────────────
    orderBtns.forEach(btn => {
        btn.addEventListener('click', () => {
            orderBtns.forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            sortOrder = btn.dataset.value;
            if (rankInput.value) { currentPage = 1; fetchPredictions(); }
        });
    });

    // ── View Toggle ──────────────────────────────────────────────
    viewCards.addEventListener('click', () => {
        viewMode = 'cards';
        viewCards.classList.add('active');
        viewList.classList.remove('active');
        resultsGrid.classList.remove('list-mode');
    });
    viewList.addEventListener('click', () => {
        viewMode = 'list';
        viewList.classList.add('active');
        viewCards.classList.remove('active');
        resultsGrid.classList.add('list-mode');
    });

    // ── Live Search (client-side within loaded page) ─────────────
    searchInput.addEventListener('input', () => {
        const query = searchInput.value.trim().toLowerCase();
        clearSearch.style.display = query ? 'block' : 'none';
        filterCards(query);
    });
    clearSearch.addEventListener('click', () => {
        searchInput.value = '';
        clearSearch.style.display = 'none';
        filterCards('');
    });

    function filterCards(query) {
        let shown = 0;
        allCards.forEach(card => {
            const text = card.dataset.searchText || '';
            const match = !query || text.includes(query);
            card.style.display = match ? '' : 'none';
            if (match) shown++;
        });
        resultsCount.textContent = query
            ? `Results (${shown} of ${totalResults})`
            : `Results (${totalResults})`;
    }

    // ── Sort/Order change re-fetches ──────────────────────────────
    sortBySelect.addEventListener('change', () => {
        if (rankInput.value) { currentPage = 1; fetchPredictions(); }
    });

    // ── Form Submit ──────────────────────────────────────────────
    form.addEventListener('submit', e => {
        e.preventDefault();
        currentPage = 1;
        fetchPredictions();
    });

    // ── Reset ────────────────────────────────────────────────────
    function resetResults() {
        resultsGrid.innerHTML = `
            <div class="landing-state">
                <div class="landing-icon">🎓</div>
                <h3>Ready to predict?</h3>
                <p>Select <strong>${activePlatform.toUpperCase()}</strong>, enter your rank, and click <strong>Predict Colleges</strong>.</p>
            </div>`;
        resultsCount.textContent = 'Results';
        filterPills.innerHTML = '';
        paginationControls.style.display = 'none';
        searchInput.value = '';
        clearSearch.style.display = 'none';
        allCards = [];
    }

    resetBtn.addEventListener('click', () => {
        rankInput.value = '';
        Object.keys(choicesMap).forEach(id => choicesMap[id].removeActiveItems());
        resetResults();
    });

    // ── Pagination ───────────────────────────────────────────────
    prevBtn.addEventListener('click',  () => { if (currentPage > 1)           { currentPage--; fetchPredictions(); } });
    nextBtn.addEventListener('click',  () => { if (currentPage < totalPages)  { currentPage++; fetchPredictions(); } });
    firstBtn.addEventListener('click', () => { if (currentPage !== 1)         { currentPage = 1;          fetchPredictions(); } });
    lastBtn.addEventListener('click',  () => { if (currentPage !== totalPages){ currentPage = totalPages; fetchPredictions(); } });

    function renderPageNumbers() {
        pageNumbers.innerHTML = '';
        const range = 2;
        const pages = new Set([1, totalPages]);
        for (let i = Math.max(1, currentPage - range); i <= Math.min(totalPages, currentPage + range); i++) pages.add(i);
        const sorted = [...pages].sort((a, b) => a - b);
        let prev = 0;
        sorted.forEach(p => {
            if (p - prev > 1) {
                const el = document.createElement('div');
                el.className = 'page-ellipsis'; el.textContent = '…';
                pageNumbers.appendChild(el);
            }
            const btn = document.createElement('div');
            btn.className = 'page-num' + (p === currentPage ? ' active' : '');
            btn.textContent = p;
            btn.addEventListener('click', () => { currentPage = p; fetchPredictions(); });
            pageNumbers.appendChild(btn);
            prev = p;
        });
    }

    // ── Build URL ────────────────────────────────────────────────
    function buildUrl() {
        const rank   = rankInput.value;
        const sortBy = sortBySelect.value;
        const endpoint = API[activePlatform].predict;
        let url = `${endpoint}?rank=${rank}&page=${currentPage}&limit=100&sort_by=${sortBy}&sort_order=${sortOrder}`;

        const append = (key, vals) => vals.forEach(v => url += `&${key}=${encodeURIComponent(v)}`);
        append('seat_types',      getChoiceValues('seat_types'));
        append('genders',         getChoiceValues('genders'));
        append('institute_types', getChoiceValues('institute_types'));
        append('years',           getChoiceValues('years'));
        append('rounds',          getChoiceValues('rounds'));
        const quotaVals = getChoiceValues('quotas');
        if (quotaVals.length) append('quotas', quotaVals);
        return url;
    }

    // ── Active Filter Pills ───────────────────────────────────────
    function updateFilterPills() {
        filterPills.innerHTML = '';
        const add = (label, vals) => {
            if (!vals.length) return;
            const pill = document.createElement('div');
            pill.className = 'filter-pill';
            pill.textContent = `${label}: ${vals.join(', ')}`;
            filterPills.appendChild(pill);
        };

        // Add a platform pill
        const platformPill = document.createElement('div');
        platformPill.className = 'filter-pill';
        platformPill.textContent = `Platform: ${activePlatform.toUpperCase()}`;
        filterPills.appendChild(platformPill);

        add('Category', getChoiceValues('seat_types'));
        add('Gender',   getChoiceValues('genders'));
        add('Type',     getChoiceValues('institute_types'));
        add('Year',     getChoiceValues('years'));
        add('Round',    getChoiceValues('rounds'));
        add('Quota',    getChoiceValues('quotas'));
    }

    // ── Fetch Predictions ────────────────────────────────────────
    async function fetchPredictions() {
        if (isFetching) return;
        isFetching = true;
        setLoading(true);
        searchInput.value = '';
        clearSearch.style.display = 'none';
        updateFilterPills();

        try {
            const res  = await fetch(buildUrl());
            const data = await res.json();
            renderResults(data);
        } catch (err) {
            console.error(err);
            resultsGrid.innerHTML = `
                <div class="empty-state">
                    <div class="empty-icon">⚠️</div>
                    <h3>Oops!</h3>
                    <p>Failed to load results. Make sure the server is running.</p>
                </div>`;
        } finally {
            isFetching = false;
            setLoading(false);
        }
    }

    function setLoading(on) {
        btnText.style.display = on ? 'none' : 'flex';
        btnLoader.style.display = on ? 'block' : 'none';
        predictBtn.disabled = on;
        if (on) {
            const label = activePlatform.toUpperCase();
            resultsGrid.innerHTML = `
                <div class="empty-state">
                    <div class="empty-icon" style="animation:spin 1s linear infinite;display:inline-block;">⏳</div>
                    <h3>Searching ${label}…</h3>
                    <p>Scanning through ${label} cutoff records</p>
                </div>`;
        }
    }

    // ── Render Results ───────────────────────────────────────────
    function renderResults(data) {
        totalResults = data.total_results;
        totalPages   = data.total_pages;
        resultsCount.textContent = `Results (${totalResults.toLocaleString()})`;

        // Pagination controls
        if (totalResults > 0) {
            paginationControls.style.display = 'flex';
            prevBtn.disabled  = currentPage <= 1;
            nextBtn.disabled  = currentPage >= totalPages;
            firstBtn.disabled = currentPage <= 1;
            lastBtn.disabled  = currentPage >= totalPages;
            renderPageNumbers();
        } else {
            paginationControls.style.display = 'none';
        }

        resultsGrid.innerHTML = '';
        allCards = [];

        if (!data.results.length) {
            resultsGrid.innerHTML = `
                <div class="empty-state">
                    <div class="empty-icon">🔍</div>
                    <h3>No results found</h3>
                    <p>Try adjusting your filters or using a higher rank.</p>
                </div>`;
            return;
        }

        data.results.forEach(college => renderCard(college));

        // Re-apply any existing search
        const q = searchInput.value.trim().toLowerCase();
        if (q) filterCards(q);
    }

    // ── Render Single Card ───────────────────────────────────────
    function renderCard(college) {
        let badgeClass = 'low', badgeIcon = '🔴';
        if      (college.chance.includes('High'))   { badgeClass = 'high';   badgeIcon = '🟢'; }
        else if (college.chance.includes('Medium')) { badgeClass = 'medium'; badgeIcon = '🟡'; }

        const typeKey  = college.institute_type.toLowerCase().replace(/[^a-z]/g,'');
        const typeClass= ['iit','nit','iiit','gfti'].includes(typeKey) ? typeKey : 'gfti';

        const platformLabel = activePlatform.toUpperCase();
        const platformClass = activePlatform;

        const card = document.createElement('div');
        card.className = 'college-card';
        card.dataset.searchText = [
            college.institute_name,
            college.academic_program,
            college.institute_type,
            college.quota,
            college.seat_type,
            String(college.closing_rank)
        ].join(' ').toLowerCase();

        card.innerHTML = `
            <div class="card-body">
                <div class="card-top">
                    <div class="college-name">${college.institute_name}</div>
                    <span class="badge ${badgeClass}">${badgeIcon} ${college.chance}</span>
                </div>
                <div class="program-name">${college.academic_program}</div>
                <div class="card-source-tag ${platformClass}">${platformLabel} · Round ${college.round_no} · ${college.year}</div>
            </div>
            <div class="card-footer">
                <div class="stat-item">
                    <div class="stat-item-label">Closing Rank</div>
                    <div class="stat-item-value rank-value">${college.closing_rank.toLocaleString()}</div>
                </div>
                <div class="stat-item">
                    <div class="stat-item-label">Opening Rank</div>
                    <div class="stat-item-value">${college.opening_rank ? college.opening_rank.toLocaleString() : '—'}</div>
                </div>
                <div class="stat-item">
                    <div class="stat-item-label">Institute Type</div>
                    <div class="stat-item-value">
                        <span class="inst-tag ${typeClass}">${college.institute_type}</span>
                    </div>
                </div>
                <div class="stat-item">
                    <div class="stat-item-label">Quota / Category</div>
                    <div class="stat-item-value">${college.quota} / ${college.seat_type}</div>
                </div>
            </div>`;

        resultsGrid.appendChild(card);
        allCards.push(card);
    }

    // ── Boot ─────────────────────────────────────────────────────
    fetchFilters();
    fetchStats();
});
