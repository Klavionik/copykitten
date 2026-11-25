use flexi_logger::{Duplicate, FileSpec, LogSpecification, Logger, WriteMode, opt_format};
use std::str::FromStr;
use std::sync::OnceLock;

static INIT: OnceLock<()> = OnceLock::new();

pub fn is_enabled() -> bool {
    std::env::var_os("COPYKITTEN_LOG").is_some()
}

pub fn init() {
    if !is_enabled() {
        return;
    }

    INIT.get_or_init(|| {
        let raw = std::env::var("COPYKITTEN_LOG").unwrap_or_default();
        let spec = LogSpecification::from_str(&raw).unwrap_or_else(|_| LogSpecification::off());

        let mut logger = Logger::with(spec).format(opt_format);

        if let Some(path) = std::env::var_os("COPYKITTEN_LOG_DIR") {
            logger = logger
                .log_to_file(
                    FileSpec::default()
                        .directory(path)
                        .basename("copykitten")
                        .suffix("log"),
                )
                .duplicate_to_stderr(Duplicate::All)
                .write_mode(WriteMode::Direct);
        } else {
            logger = logger.log_to_stderr();
        }

        let _ = logger.start();
    });
}
