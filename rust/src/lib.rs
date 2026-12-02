use pyo3::exceptions::PyOSError;
use pyo3::prelude::*;
use sha2::{Digest, Sha256};
use std::fs::File;
use std::io::{BufReader, Read};
use std::path::Path;

const CHUNK_SIZE: usize = 64 * 1024;

/// Calcula el hash SHA-256 de un archivo leyendo en streaming de 64 KB.
#[pyfunction]
fn fast_hash_file(path: &str) -> PyResult<String> {
    let file = File::open(Path::new(path))
        .map_err(|e| PyOSError::new_err(format!("No se pudo abrir '{path}': {e}")))?;
    let mut reader = BufReader::with_capacity(CHUNK_SIZE, file);
    let mut hasher = Sha256::new();
    let mut buf = [0u8; CHUNK_SIZE];

    loop {
        let n = reader
            .read(&mut buf)
            .map_err(|e| PyOSError::new_err(format!("Error leyendo '{path}': {e}")))?;
        if n == 0 {
            break;
        }
        hasher.update(&buf[..n]);
    }

    let digest = hasher.finalize();
    let mut out = String::with_capacity(digest.len() * 2);
    for byte in digest {
        use std::fmt::Write;
        let _ = write!(&mut out, "{byte:02x}");
    }
    Ok(out)
}

fn detect_magic(head: &[u8]) -> Option<&'static str> {
    if head.len() >= 12 && &head[4..8] == b"ftyp" {
        return Some("mp4");
    }
    if head.len() >= 4 && head[..4] == [0x1A, 0x45, 0xDF, 0xA3] {
        return Some("webm/mkv");
    }
    if head.len() >= 8 && head[..8] == [0x89, b'P', b'N', b'G', 0x0D, 0x0A, 0x1A, 0x0A] {
        return Some("png");
    }
    if head.len() >= 3 && head[..3] == [0xFF, 0xD8, 0xFF] {
        return Some("jpeg");
    }
    if head.len() >= 6 && (&head[..6] == b"GIF87a" || &head[..6] == b"GIF89a") {
        return Some("gif");
    }
    if head.len() >= 12 && &head[..4] == b"RIFF" && &head[8..12] == b"WEBP" {
        return Some("webp");
    }
    if head.len() >= 4 && &head[..4] == b"OggS" {
        return Some("ogg");
    }
    if head.len() >= 2 && &head[..2] == b"BM" {
        return Some("bmp");
    }
    None
}

/// Prevalida existencia, tamaño máximo y firma mágica antes de invocar FFmpeg.
/// Devuelve ``(ok, detalle, size_bytes)``.
#[pyfunction]
#[pyo3(signature = (path, max_bytes = 0))]
fn prevalidate_media_file(path: &str, max_bytes: u64) -> PyResult<(bool, String, u64)> {
    let p = Path::new(path);
    let meta = match std::fs::metadata(p) {
        Ok(m) => m,
        Err(e) => return Ok((false, format!("No accesible: {e}"), 0)),
    };
    if !meta.is_file() {
        return Ok((false, "La ruta no es un archivo regular.".to_string(), 0));
    }
    let size = meta.len();
    if size == 0 {
        return Ok((false, "El archivo está vacío (0 bytes).".to_string(), 0));
    }
    if max_bytes > 0 && size > max_bytes {
        return Ok((
            false,
            format!("El archivo supera el límite de {max_bytes} bytes ({size} bytes)."),
            size,
        ));
    }

    let mut file = match File::open(p) {
        Ok(f) => f,
        Err(e) => return Ok((false, format!("No se pudo abrir: {e}"), size)),
    };
    let mut head = [0u8; 16];
    let n = file.read(&mut head).unwrap_or(0);
    match detect_magic(&head[..n]) {
        Some(kind) => Ok((true, kind.to_string(), size)),
        None => Ok((false, "Cabecera multimedia no reconocida.".to_string(), size)),
    }
}

#[pymodule]
fn botstickers_rs(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(fast_hash_file, m)?)?;
    m.add_function(wrap_pyfunction!(prevalidate_media_file, m)?)?;
    Ok(())
}
