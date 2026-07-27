/**
 * Ultimate Snippet Finder v8 - Frontend Logic
 * Bridges HTML/CSS with Python backend via Eel.
 */

// ==================== STATE ====================
let isProcessing = false;
let lastSelectedRow = null;
let currentSearchResults = [];

// ==================== FOLDER MANAGEMENT ====================

function browseFolder() {
    eel.browse_folder()(function(folderPath) {
        if (folderPath) {
            document.getElementById('folderPath').value = folderPath;
        }
    });
}

function browseSnippet() {
    eel.browse_snippet()(function(filePath) {
        if (filePath) {
            document.getElementById('snippetPath').value = filePath;
        }
    });
}

// ==================== INDEXING ====================

function startIndex(mode) {
    const folderPath = document.getElementById('folderPath').value;
    if (!folderPath) {
        showAlert('Peringatan', 'Silakan pilih folder target terlebih dahulu.');
        return;
    }
    if (isProcessing) return;

    isProcessing = true;
    const forceReindex = document.getElementById('forceReindex').checked;
    const displayMode = mode === 'normal' ? 'File Biasa (Normal)' : 'File Kompresi (Archive)';

    setButtonsDisabled(true);
    document.getElementById('btnStop').disabled = false;
    updateStatus('Sedang memproses folder...');

    eel.start_indexing(folderPath, forceReindex, displayMode)();
}

function stopProcess() {
    eel.stop_process()();
    updateStatus('Menghentikan proses dengan aman... Mohon tunggu sejenak.');
    document.getElementById('btnStop').disabled = true;
}

// ==================== SEARCH ====================

function startSearch() {
    const snippetPath = document.getElementById('snippetPath').value;
    const folderPath = document.getElementById('folderPath').value;
    const searchMode = document.getElementById('searchMode').value;

    if (!snippetPath) {
        showAlert('Peringatan', 'Silakan pilih snippet gambar terlebih dahulu.');
        return;
    }
    if (!folderPath) {
        showAlert('Peringatan', 'Silakan pilih folder target terlebih dahulu.');
        return;
    }
    if (isProcessing) return;

    isProcessing = true;
    currentSearchResults = [];
    clearTable();
    updateStatus('Mencari... Hasil akan muncul otomatis.');

    setButtonsDisabled(true);
    document.getElementById('btnStop').disabled = false;

    eel.start_searching(snippetPath, folderPath, searchMode)();
}

function clearResults() {
    currentSearchResults = [];
    clearTable();
    clearPreview();
}

// ==================== TABLE MANAGEMENT ====================

function addResult(result) {
    const tbody = document.getElementById('resultBody');
    const emptyRow = tbody.querySelector('.empty-table');
    if (emptyRow) {
        tbody.innerHTML = '';
    }

    const tr = document.createElement('tr');
    tr.dataset.index = tbody.children.length;

    const score = parseFloat(result.score);
    let scoreClass = 'match-low';
    if (score >= 70) scoreClass = 'match-high';
    else if (score >= 40) scoreClass = 'match-medium';

    tr.innerHTML =
        '<td title="' + escapeHtml(result.display_name) + '">' + escapeHtml(result.display_name) + '</td>' +
        '<td title="' + escapeHtml(result.path) + '">' + escapeHtml(result.path) + '</td>' +
        '<td class="' + scoreClass + '">' + escapeHtml(result.score) + '</td>' +
        '<td><span class="status-badge ' + escapeHtml(result.ftype) + '">' + escapeHtml(result.ftype) + '</span></td>';

    tr.addEventListener('click', function() {
        if (lastSelectedRow) {
            lastSelectedRow.classList.remove('selected');
        }
        this.classList.add('selected');
        lastSelectedRow = this;

        const index = parseInt(this.dataset.index, 10);
        if (currentSearchResults[index]) {
            document.getElementById('btnOpenLocation').disabled = false;
            loadPreview(currentSearchResults[index]);
        }
    });

    tbody.appendChild(tr);
    updateResultCount();
}

function clearTable() {
    const tbody = document.getElementById('resultBody');
    tbody.innerHTML = '<tr><td colspan="4" class="empty-table">Belum ada hasil pencarian</td></tr>';
    lastSelectedRow = null;
    document.getElementById('btnOpenLocation').disabled = true;
    updateResultCount();
}

function updateResultCount() {
    const rows = document.querySelectorAll('#resultBody tr:not(.empty-table)');
    document.getElementById('resultCount').textContent = rows.length + ' ditemukan';
}

function sortResults() {
    // Sort by score descending and re-render
    currentSearchResults.sort(function(a, b) {
        return parseFloat(b.score) - parseFloat(a.score);
    });

    const tbody = document.getElementById('resultBody');
    // Remove all rows except empty
    const rows = tbody.querySelectorAll('tr:not(.empty-table)');
    rows.forEach(function(row) { row.remove(); });

    // Re-add in sorted order
    currentSearchResults.forEach(function(result, index) {
        const tr = document.createElement('tr');
        tr.dataset.index = index;

        const score = parseFloat(result.score);
        let scoreClass = 'match-low';
        if (score >= 70) scoreClass = 'match-high';
        else if (score >= 40) scoreClass = 'match-medium';

        tr.innerHTML =
            '<td title="' + escapeHtml(result.display_name) + '">' + escapeHtml(result.display_name) + '</td>' +
            '<td title="' + escapeHtml(result.path) + '">' + escapeHtml(result.path) + '</td>' +
            '<td class="' + scoreClass + '">' + escapeHtml(result.score) + '</td>' +
            '<td><span class="status-badge ' + escapeHtml(result.ftype) + '">' + escapeHtml(result.ftype) + '</span></td>';

        tr.addEventListener('click', function() {
            if (lastSelectedRow) {
                lastSelectedRow.classList.remove('selected');
            }
            this.classList.add('selected');
            lastSelectedRow = this;

            const idx = parseInt(this.dataset.index, 10);
            if (currentSearchResults[idx]) {
                document.getElementById('btnOpenLocation').disabled = false;
                loadPreview(currentSearchResults[idx]);
            }
        });

        tbody.appendChild(tr);
    });
}

// ==================== PREVIEW ====================

function loadPreview(resultItem) {
    const previewContent = document.getElementById('previewContent');
    previewContent.innerHTML = '<span class="preview-placeholder">Memuat preview...</span>';

    eel.get_preview_image(resultItem.path, resultItem.ftype)(function(imgData) {
        if (imgData) {
            previewContent.innerHTML = '<img src="data:image/png;base64,' + imgData + '" alt="Preview">';
        } else {
            previewContent.innerHTML = '<div class="preview-info">📄 Preview tidak tersedia untuk file ini</div>';
        }
    });
}

function clearPreview() {
    document.getElementById('previewContent').innerHTML = '<span class="preview-placeholder">[Pilih baris untuk melihat preview]</span>';
}

// ==================== FILE ACTIONS ====================

function openFileLocation() {
    if (!lastSelectedRow) return;
    const index = parseInt(lastSelectedRow.dataset.index, 10);
    if (currentSearchResults[index]) {
        eel.open_file_location(currentSearchResults[index].path)();
    }
}

// ==================== CALLBACKS FROM PYTHON ====================

function updateProgress(current, total) {
    const percent = total > 0 ? (current / total) * 100 : 0;
    document.getElementById('progressFill').style.width = percent + '%';
    document.getElementById('progressPercent').textContent = Math.round(percent) + '%';
    document.getElementById('counterText').textContent = 'Memproses: ' + current + ' / ' + total + ' file';
}

function updateStatus(status) {
    document.getElementById('statusText').textContent = 'Status: ' + status;
}

function onMatchFound(resultItem) {
    // resultItem: [display_name, path, score, ftype]
    currentSearchResults.push({
        display_name: resultItem[0],
        path: resultItem[1],
        score: resultItem[2],
        ftype: resultItem[3]
    });
    sortResults();
    updateStatus('Ditemukan ' + currentSearchResults.length + ' kecocokan sejauh ini...');
}

function onIndexDone(message) {
    isProcessing = false;
    resetButtons();
    setButtonsDisabled(false);
    document.getElementById('btnStop').disabled = true;
    document.getElementById('progressFill').style.width = '100%';
    document.getElementById('progressPercent').textContent = '100%';
    updateStatus('Siap.');
    showAlert('Indexing Selesai!', message);
}

function onSearchDone(foundCount) {
    isProcessing = false;
    resetButtons();
    setButtonsDisabled(false);
    document.getElementById('btnStop').disabled = true;
    document.getElementById('progressFill').style.width = '100%';
    document.getElementById('progressPercent').textContent = '100%';
    updateStatus('Pencarian selesai! Total ' + foundCount + ' hasil didapat.');

    if (foundCount === 0) {
        showAlert('Info', 'Tidak ada kecocokan. Pastikan folder sudah di-index.');
    }
}

function onSearchStopped() {
    isProcessing = false;
    resetButtons();
    setButtonsDisabled(false);
    document.getElementById('btnStop').disabled = true;
    updateStatus('Pencarian dihentikan.');
}

function onProcessStopped() {
    isProcessing = false;
    resetButtons();
    setButtonsDisabled(false);
    document.getElementById('btnStop').disabled = true;
    updateStatus('Proses dihentikan.');
}

// ==================== UI HELPERS ====================

function setButtonsDisabled(disabled) {
    document.getElementById('btnIndexNormal').disabled = disabled;
    document.getElementById('btnIndexArchive').disabled = disabled;
    document.getElementById('btnSearch').disabled = disabled;
    document.getElementById('btnBrowse').disabled = disabled;
    document.getElementById('btnSnippetBrowse').disabled = disabled;
}

function resetButtons() {
    document.getElementById('btnIndexNormal').disabled = false;
    document.getElementById('btnIndexArchive').disabled = false;
    document.getElementById('btnSearch').disabled = false;
    document.getElementById('btnBrowse').disabled = false;
    document.getElementById('btnSnippetBrowse').disabled = false;
}

function showAlert(title, message) {
    const modal = document.getElementById('alertModal');
    document.getElementById('alertTitle').textContent = title;
    document.getElementById('alertMessage').textContent = message;
    modal.classList.remove('hidden');
    document.getElementById('alertOk').onclick = function() {
        modal.classList.add('hidden');
    };
    // Click outside to close
    modal.onclick = function(e) {
        if (e.target === modal) {
            modal.classList.add('hidden');
        }
    };
}

// ==================== UTILITIES ====================

function escapeHtml(text) {
    if (!text) return '';
    var div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

// ==================== KEYBOARD SHORTCUTS ====================

document.addEventListener('keydown', function(e) {
    if (e.key === 'Escape') {
        document.getElementById('alertModal').classList.add('hidden');
    }
});

// ==================== INIT ====================

document.addEventListener('DOMContentLoaded', function() {
    updateStatus('Menunggu instruksi...');
    updateProgress(0, 0);
});

