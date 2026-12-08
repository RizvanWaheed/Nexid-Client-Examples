//! Enroll, verify and identify a face.
//!   NEXID_URL=http://127.0.0.1:8080 NEXID_TOKEN_URL=http://127.0.0.1:8080/connect/token \
//!   NEXID_CLIENT_ID=demo NEXID_CLIENT_SECRET=demo cargo run --example enroll_verify -- face.jpg
use nexid_biometrics::{
    modality, Capture, Client, ClientCredentials, Error, Image, SubjectQuery, SubjectUpdate,
    TokenSource,
};

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    let env = |k: &str| std::env::var(k).unwrap_or_else(|_| panic!("set {k}"));
    let path = std::env::args()
        .nth(1)
        .expect("usage: enroll_verify <face.jpg>");

    let tokens = TokenSource::ClientCredentials(ClientCredentials::new(
        env("NEXID_TOKEN_URL"),
        env("NEXID_CLIENT_ID"),
        env("NEXID_CLIENT_SECRET"),
        &[
            "biometrics.enroll",
            "biometrics.verify",
            "biometrics.identify",
            "biometrics.admin",
        ],
    ));
    let client = Client::new(&env("NEXID_URL"), Some(tokens))?;
    let face = client.modality(modality::FACE);
    let capture = Capture {
        images: vec![Image::jpeg(tokio::fs::read(path).await?)],
        source: Some("Camera".into()),
        ..Default::default()
    };

    let external_id = format!("CNIC-{}", &uuid::Uuid::new_v4().simple().to_string()[..12]);
    let subject = client
        .create_subject(&external_id, Some("Demo Subject"))
        .await?;
    println!("subject   {} {}", subject.id, subject.external_id);

    let steps = async {
        let enrolled = face.enroll(&subject.id, &capture, None).await?;
        println!(
            "enrolled  {} quality {:.1}",
            enrolled.template_id, enrolled.quality
        );
        let verified = face.verify(&subject.id, &capture).await?;
        println!(
            "verified  {:?} score {:?} threshold {}",
            verified.decision, verified.score, verified.threshold
        );
        let found = face.identify(&capture, Some(5)).await?;
        println!(
            "identify  {:?} candidates {} gallery {}",
            found.decision,
            found.candidates.len(),
            found.gallery_size
        );
        println!(
            "templates {}",
            client.subject_templates(&subject.id).await?.templates.len()
        );
        let page = client
            .list_subjects(&SubjectQuery {
                search: Some(subject.external_id.clone()),
                take: Some(10),
                ..Default::default()
            })
            .await?;
        println!("listed    {}", page.total);
        let renamed = client
            .update_subject(
                &subject.id,
                &SubjectUpdate {
                    display_name: Some("Demo Subject (renamed)".into()),
                    ..Default::default()
                },
            )
            .await?;
        println!("renamed   {}", renamed.display_name.unwrap_or_default());
        Ok::<_, Error>(())
    };
    match steps.await {
        Err(Error::Api(p)) if p.is_capture_rejected() => {
            eprintln!(
                "capture rejected ({}): {}. Ask the subject to retake.",
                p.code, p.detail
            );
            std::process::exit(2);
        }
        other => other?,
    }

    if let Err(Error::Api(p)) = client.find_subject("does-not-exist").await {
        println!("error     {} {}", p.status, p.code);
    }
    client.delete_subject(&subject.id).await?;
    println!("deleted   {}", subject.id);
    Ok(())
}
