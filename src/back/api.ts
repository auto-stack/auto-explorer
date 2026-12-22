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
