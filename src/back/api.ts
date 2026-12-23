// Type Definitions

export interface DirEntry {
    name: string;
    path: string;
    is_dir: boolean;
    size: number;
    mtime: number;
}

export interface DirListing {
    ok: boolean;
    path: string;
    entries: DirEntry[];
}

export interface TextHead {
    ok: boolean;
    head: string;
    total: number;
}

// API Functions

export async function fs_list(path: string): Promise<DirListing> {
    const response = await fetch(`/api/fs/list?path=${encodeURIComponent(path)}`, {
        method: 'GET',
        headers: { 'Content-Type': 'application/json' },
    });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return response.json();
}

export async function fs_home(): Promise<string> {
    const response = await fetch(`/api/fs/home`, {
        method: 'GET',
        headers: { 'Content-Type': 'application/json' },
    });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return response.json();
}

export async function fs_drives(): Promise<DirEntry[]> {
    const response = await fetch(`/api/fs/drives`, {
        method: 'GET',
        headers: { 'Content-Type': 'application/json' },
    });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return response.json();
}

export async function fs_text(path: string): Promise<TextHead> {
    const response = await fetch(`/api/fs/text?path=${encodeURIComponent(path)}`, {
        method: 'GET',
        headers: { 'Content-Type': 'application/json' },
    });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return response.json();
}

export async function explorer_download_intent(): Promise<string> {
    const response = await fetch(`/api/explorer-downloads/intent`, {
        method: 'GET',
        headers: { 'Content-Type': 'application/json' },
    });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return response.json();
}

export async function explorer_download_list(): Promise<string> {
    const response = await fetch(`/api/explorer-downloads/list`, {
        method: 'GET',
        headers: { 'Content-Type': 'application/json' },
    });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return response.json();
}

export async function explorer_download_submit(request_id: string, url: string, directory: string): Promise<string> {
    const response = await fetch(`/api/explorer-downloads/submit`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ request_id, url, directory }),
    });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return response.json();
}

export async function explorer_download_action(task_id: string, action: string): Promise<string> {
    const response = await fetch(`/api/explorer-downloads/action`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ task_id, action }),
    });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return response.json();
}

export interface FsOpResult {
    ok: boolean;
    error: string;
    path: string;
}

export interface TransferBatchResult {
    done: number;
    failed: number;
    results: FsOpResult[];
}

export async function fs_transfer_batch(dst_dir: string, items_json: string): Promise<TransferBatchResult> {
    const response = await fetch(`/api/fs/transfer-batch`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ dst_dir, items_json }),
    });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return response.json();
}

export interface DirNamesAll {
    ok: boolean;
    path: string;
    req_seq: number;
    total: number;
    error_kind: string;
    names_json: string;
}

export interface MetaPage {
    ok: boolean;
    path: string;
    req_seq: number;
    batch: number;
    cursor: number;
    next_cursor: number;
    total: number;
    done: boolean;
    error_kind: string;
    sizes_json: string;
    mtimes_json: string;
    isdirs_json: string;
}


export async function fs_names_all(path: string, req_seq: number): Promise<DirNamesAll> {
    const response = await fetch(`/api/fs/names-all`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ path, req_seq }),
    });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return response.json();
}

export async function fs_meta_page(path: string, cursor: number, limit: number, req_seq: number, batch: number): Promise<MetaPage> {
    const response = await fetch(`/api/fs/meta-page`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ path, cursor, limit, req_seq, batch }),
    });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return response.json();
}

export interface FirstBatch {
    ok: boolean;
    path: string;
    req_seq: number;
    total: number;
    meta_count: number;
    error_kind: string;
    names_json: string;
    sizes_json: string;
    mtimes_json: string;
    isdirs_json: string;
}

export async function fs_first_batch(path: string, req_seq: number, meta_limit: number): Promise<FirstBatch> {
    const response = await fetch(`/api/fs/first-batch`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ path, req_seq, meta_limit }),
    });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return response.json();
}

export interface DirSizePage {
    ok: boolean;
    req_seq: number;
    scan_seq: number;
    panel_id: string;
    files: number;
    bytes: number;
    err_kind: string;
    dirs_join: string;
    link_dirs: number;
    file_errs: number;
    trunc: boolean;
}

export async function fs_dir_size_page(path: string, req_seq: number, scan_seq: number, panel_id: string): Promise<DirSizePage> {
    const response = await fetch(`/api/fs/dir-size-page`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ path, req_seq, scan_seq, panel_id }),
    });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return response.json();
}

export interface SearchPage {
    ok: boolean;
    path: string;
    req_seq: number;
    scan_seq: number;
    panel_id: string;
    offset: number;
    next_offset: number;
    total: number;
    done: boolean;
    error_kind: string;
    names_json: string;
    isdirs_json: string;
    sizes_json: string;
    mtimes_json: string;
    dirs_join: string;
    link_dirs: number;
}

export async function fs_search_page(path: string, offset: number, limit: number, req_seq: number, scan_seq: number, panel_id: string): Promise<SearchPage> {
    const response = await fetch(`/api/fs/search-page`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ path, offset, limit, req_seq, scan_seq, panel_id }),
    });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return response.json();
}

export interface TransferItemResult {
    ok: boolean;
    error: string;
    path: string;
    dst_path: string;
    skipped: boolean;
    renamed: boolean;
    conflict: boolean;
    src_kept: boolean;
    job_seq: number;
}

export async function fs_transfer_item(src_path: string, dst_dir: string, name: string, op: string, choice: string, job_seq: number): Promise<TransferItemResult> {
    const response = await fetch(`/api/fs/transfer-item`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ src_path, dst_dir, name, op, choice, job_seq }),
    });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return response.json();
}

export interface VerifyPathsResult {
    ok: boolean;
    exists_json: string;
    count: number;
}

export async function fs_verify_paths(paths_json: string): Promise<VerifyPathsResult> {
    const response = await fetch(`/api/fs/verify-paths`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ paths_json }),
    });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return response.json();
}
