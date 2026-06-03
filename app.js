const API_BASE = 'http://localhost:6173/api';

let equipmentData = [];
let membersData = [];
let borrowData = [];

document.addEventListener('DOMContentLoaded', () => {
    initTabs();
    loadAllData();
});

function initTabs() {
    document.querySelectorAll('.tab-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            const tab = btn.dataset.tab;
            document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
            document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
            btn.classList.add('active');
            document.getElementById(tab).classList.add('active');
        });
    });
}

async function loadAllData() {
    await Promise.all([
        loadEquipment(),
        loadMembers(),
        loadBorrowRecords(),
        loadOverdueRecords(),
        loadMonthlyStats()
    ]);
}

async function loadEquipment() {
    const res = await fetch(`${API_BASE}/equipment`);
    equipmentData = await res.json();
    renderEquipment();
}

async function loadMembers() {
    const res = await fetch(`${API_BASE}/members`);
    membersData = await res.json();
    renderMembers();
}

async function loadBorrowRecords() {
    const res = await fetch(`${API_BASE}/borrow-records`);
    borrowData = await res.json();
    renderBorrowRecords();
}

async function loadOverdueRecords() {
    const res = await fetch(`${API_BASE}/overdue-records`);
    const records = await res.json();
    const container = document.getElementById('overdue-list');
    
    if (records.length === 0) {
        container.innerHTML = '<p class="empty">暂无逾期记录</p>';
        return;
    }
    
    container.innerHTML = records.map(r => `
        <div class="overdue-item">
            <strong>${r.nickname}</strong> - ${r.equipment_name}
            <span class="overdue-days">逾期 ${r.overdue_days} 天</span>
        </div>
    `).join('');
}

async function loadMonthlyStats() {
    const res = await fetch(`${API_BASE}/monthly-stats`);
    const stats = await res.json();
    const container = document.getElementById('monthly-stats');
    
    if (stats.length === 0) {
        container.innerHTML = '<p class="empty">本月暂无借出记录</p>';
        return;
    }
    
    container.innerHTML = stats.map(s => `
        <div class="stat-item">
            <span>${s.type}</span>
            <span class="stat-count">${s.count} 次</span>
        </div>
    `).join('');
}

function renderEquipment() {
    const typeFilter = document.getElementById('eq-type-filter').value;
    const statusFilter = document.getElementById('eq-status-filter').value;
    
    const filtered = equipmentData.filter(e => {
        if (typeFilter && e.type !== typeFilter) return false;
        if (statusFilter && e.status !== statusFilter) return false;
        return true;
    });
    
    document.getElementById('equipment-list').innerHTML = filtered.map(e => `
        <tr>
            <td>${e.id}</td>
            <td>${e.name}</td>
            <td><span class="badge badge-type">${e.type}</span></td>
            <td><span class="badge badge-${getStatusClass(e.status)}">${e.status}</span></td>
            <td>
                <button class="btn btn-sm btn-secondary" onclick="editEquipment(${e.id})">编辑</button>
                <button class="btn btn-sm btn-danger" onclick="deleteEquipment(${e.id})">删除</button>
            </td>
        </tr>
    `).join('');
}

function renderMembers() {
    const levelFilter = document.getElementById('member-level-filter').value;
    
    const filtered = membersData.filter(m => {
        if (levelFilter && m.level !== levelFilter) return false;
        return true;
    });
    
    document.getElementById('member-list').innerHTML = filtered.map(m => `
        <tr>
            <td>${m.id}</td>
            <td>${m.nickname}</td>
            <td>${m.phone}</td>
            <td><span class="badge badge-${getLevelClass(m.level)}">${m.level}</span></td>
            <td>
                <button class="btn btn-sm btn-secondary" onclick="editMember(${m.id})">编辑</button>
                <button class="btn btn-sm btn-danger" onclick="deleteMember(${m.id})">删除</button>
            </td>
        </tr>
    `).join('');
}

function renderBorrowRecords() {
    document.getElementById('borrow-list').innerHTML = borrowData.map(b => {
        const isOverdue = !b.return_date && b.overdue_days > 7;
        return `
        <tr>
            <td>${b.id}</td>
            <td>${b.nickname}</td>
            <td>${b.equipment_name}</td>
            <td><span class="badge badge-type">${b.equipment_type}</span></td>
            <td>${b.borrow_date}</td>
            <td>${b.return_date || '-'}</td>
            <td>
                ${!b.return_date 
                    ? `<span class="badge badge-${isOverdue ? 'danger' : 'warning'}">${isOverdue ? '逾期' : '借用中'}</span>` 
                    : '<span class="badge badge-success">已归还</span>'}
                ${isOverdue ? `<span class="overdue-days-inline">逾期 ${b.overdue_days} 天</span>` : ''}
            </td>
            <td>
                ${!b.return_date ? `<button class="btn btn-sm btn-success" onclick="returnEquipment(${b.id})">归还</button>` : '-'}
            </td>
        </tr>
    `}).join('');
}

function getStatusClass(status) {
    const map = {
        '可借': 'success',
        '借出': 'warning',
        '维修': 'info',
        '报废': 'danger'
    };
    return map[status] || 'info';
}

function getLevelClass(level) {
    const map = {
        '入门': 'info',
        '初级': 'success',
        '中级': 'warning',
        '高级': 'danger'
    };
    return map[level] || 'info';
}

function filterEquipment() {
    renderEquipment();
}

function filterMembers() {
    renderMembers();
}

function openEquipmentModal() {
    document.getElementById('eq-modal-title').textContent = '添加装备';
    document.getElementById('equipment-form').reset();
    document.getElementById('eq-id').value = '';
    openModal('equipment-modal');
}

function editEquipment(id) {
    const eq = equipmentData.find(e => e.id === id);
    if (!eq) return;
    
    document.getElementById('eq-modal-title').textContent = '编辑装备';
    document.getElementById('eq-id').value = eq.id;
    document.getElementById('eq-name').value = eq.name;
    document.getElementById('eq-type').value = eq.type;
    document.getElementById('eq-status').value = eq.status;
    openModal('equipment-modal');
}

async function saveEquipment(e) {
    e.preventDefault();
    
    const id = document.getElementById('eq-id').value;
    const data = {
        name: document.getElementById('eq-name').value,
        type: document.getElementById('eq-type').value,
        status: document.getElementById('eq-status').value
    };
    
    const url = id ? `${API_BASE}/equipment/${id}` : `${API_BASE}/equipment`;
    const method = id ? 'PUT' : 'POST';
    
    await fetch(url, {
        method,
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(data)
    });
    
    closeModal('equipment-modal');
    await loadEquipment();
    await loadBorrowRecords();
}

async function deleteEquipment(id) {
    if (!confirm('确定删除此装备？')) return;
    
    await fetch(`${API_BASE}/equipment/${id}`, { method: 'DELETE' });
    await loadEquipment();
}

function openMemberModal() {
    document.getElementById('member-modal-title').textContent = '添加会员';
    document.getElementById('member-form').reset();
    document.getElementById('member-id').value = '';
    openModal('member-modal');
}

function editMember(id) {
    const m = membersData.find(x => x.id === id);
    if (!m) return;
    
    document.getElementById('member-modal-title').textContent = '编辑会员';
    document.getElementById('member-id').value = m.id;
    document.getElementById('member-nickname').value = m.nickname;
    document.getElementById('member-phone').value = m.phone;
    document.getElementById('member-level').value = m.level;
    openModal('member-modal');
}

async function saveMember(e) {
    e.preventDefault();
    
    const id = document.getElementById('member-id').value;
    const data = {
        nickname: document.getElementById('member-nickname').value,
        phone: document.getElementById('member-phone').value,
        level: document.getElementById('member-level').value
    };
    
    const url = id ? `${API_BASE}/members/${id}` : `${API_BASE}/members`;
    const method = id ? 'PUT' : 'POST';
    
    await fetch(url, {
        method,
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(data)
    });
    
    closeModal('member-modal');
    await loadMembers();
}

async function deleteMember(id) {
    if (!confirm('确定删除此会员？')) return;
    
    await fetch(`${API_BASE}/members/${id}`, { method: 'DELETE' });
    await loadMembers();
}

async function openBorrowModal() {
    const memberSelect = document.getElementById('borrow-member');
    const eqSelect = document.getElementById('borrow-equipment');
    
    memberSelect.innerHTML = membersData.map(m => 
        `<option value="${m.id}">${m.nickname} (${m.phone})</option>`
    ).join('');
    
    const availableEq = equipmentData.filter(e => e.status === '可借');
    eqSelect.innerHTML = availableEq.map(e => 
        `<option value="${e.id}">${e.name} - ${e.type}</option>`
    ).join('');
    
    if (availableEq.length === 0) {
        alert('暂无可用装备');
        return;
    }
    
    openModal('borrow-modal');
}

async function saveBorrow(e) {
    e.preventDefault();
    
    const data = {
        member_id: parseInt(document.getElementById('borrow-member').value),
        equipment_id: parseInt(document.getElementById('borrow-equipment').value)
    };
    
    const res = await fetch(`${API_BASE}/borrow`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(data)
    });
    
    const result = await res.json();
    if (result.error) {
        alert(result.error);
        return;
    }
    
    closeModal('borrow-modal');
    await Promise.all([loadEquipment(), loadBorrowRecords(), loadOverdueRecords(), loadMonthlyStats()]);
}

async function returnEquipment(recordId) {
    if (!confirm('确认归还此装备？')) return;
    
    await fetch(`${API_BASE}/return`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ record_id: recordId })
    });
    
    await Promise.all([loadEquipment(), loadBorrowRecords(), loadOverdueRecords()]);
}

function openModal(id) {
    document.getElementById(id).style.display = 'block';
}

function closeModal(id) {
    document.getElementById(id).style.display = 'none';
}

window.onclick = function(e) {
    document.querySelectorAll('.modal').forEach(m => {
        if (e.target === m) {
            m.style.display = 'none';
        }
    });
};
