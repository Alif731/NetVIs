using System.Text.Json.Serialization;

namespace NetVis.UI.Models
{
    public class FlowData
    {
        // Adding '?' makes these properties nullable, fixing build errors.
        [JsonPropertyName("protocol")]
        public string? Protocol { get; set; }

        [JsonPropertyName("source")]
        public string? Source { get; set; }

        [JsonPropertyName("destination")]
        public string? Destination { get; set; }

        [JsonPropertyName("prediction")]
        public string? Prediction { get; set; }

        [JsonPropertyName("confidence")]
        public string? Confidence { get; set; }
    }
}

