// Enroll, verify and identify a face. Settings: appsettings.json or NexidBiometrics__* environment variables.
//   dotnet run -- face.jpg
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Nexid.Biometrics.Client;
using Nexid.Biometrics.Client.Models;

var builder = Host.CreateApplicationBuilder(args);
builder.Services.AddNexidBiometricsClient(builder.Configuration);
using var host = builder.Build();

var client = host.Services.GetRequiredService<NexidBiometricsClient>();
var face = client.Modality(ModalitySlugs.Face);
var capture = Capture.Of(await CaptureImage.FromFileAsync(args[0]), source: CaptureSource.Camera);

var subject = await client.CreateSubjectAsync($"CNIC-{Guid.NewGuid():N}"[..17], "Demo Subject");
Console.WriteLine($"subject   {subject.Id} {subject.ExternalId}");
try
{
    var enrolled = await face.EnrollAsync(subject.Id, capture);
    Console.WriteLine($"enrolled  {enrolled.TemplateId} quality {enrolled.Quality:F1}");

    var verified = await face.VerifyAsync(subject.Id, capture);
    Console.WriteLine($"verified  {verified.Decision} score {verified.Score:F2} threshold {verified.Threshold:F2}");

    var found = await face.IdentifyAsync(capture, maxCandidates: 5);
    Console.WriteLine($"identify  {found.Decision} candidates {found.Candidates.Count} gallery {found.GallerySize}");

    var templates = await client.GetSubjectTemplatesAsync(subject.Id);
    Console.WriteLine($"templates {templates.Templates.Count}");

    var page = await client.ListSubjectsAsync(new SubjectQuery(Search: subject.ExternalId, Take: 10));
    Console.WriteLine($"listed    {page.Total}");
    var renamed = await client.UpdateSubjectAsync(subject.Id, new SubjectUpdate(DisplayName: "Demo Subject (renamed)"));
    Console.WriteLine($"renamed   {renamed.DisplayName}");
}
catch (NexidApiException e) when (e.IsCaptureRejected)
{
    Console.Error.WriteLine($"capture rejected ({e.Code}): {e.Detail}. Ask the subject to retake.");
    return 2;
}

try
{
    await client.FindSubjectAsync("does-not-exist");
}
catch (NexidApiException e)
{
    Console.WriteLine($"error     {(int)e.Status} {e.Code}");
}

await client.DeleteSubjectAsync(subject.Id);
Console.WriteLine($"deleted   {subject.Id}");
return 0;
