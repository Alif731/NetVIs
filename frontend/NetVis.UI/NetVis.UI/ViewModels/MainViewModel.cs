#nullable enable
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using Microsoft.UI;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Media;
using NetVis.UI.Models;
using SocketIOClient;
using System;
using System.Collections.Generic;
using System.Collections.ObjectModel;
using System.Text.Json;
using System.Threading.Tasks;

namespace NetVis.UI.ViewModels
{
    public partial class MainViewModel : ObservableObject
    {
        private SocketIOClient.SocketIO? _socket;
        private readonly List<FlowData> _flowBatch = new();
        private readonly DispatcherTimer _uiUpdateTimer;

        [ObservableProperty]
        private string _statusText = "Disconnected";

        [ObservableProperty]
        private SolidColorBrush _statusIndicatorFill = new(Colors.Gray);

        [ObservableProperty]
        [NotifyCanExecuteChangedFor(nameof(StartCaptureCommand))]
        [NotifyCanExecuteChangedFor(nameof(StopCaptureCommand))]
        private bool _isCapturing = false; // Changed from IsConnected for clarity

        public ObservableCollection<FlowData> Flows { get; } = new();

        public MainViewModel()
        {
            _uiUpdateTimer = new DispatcherTimer { Interval = TimeSpan.FromMilliseconds(200) };
            _uiUpdateTimer.Tick += UiUpdateTimer_Tick;
        }

        private async Task ConnectAndStartAsync()
        {
            StatusText = "Connecting...";

            _socket = new SocketIOClient.SocketIO("http://127.0.0.1:8008");

            _socket.OnConnected += async (sender, e) =>
            {
                // This logic now happens after connection is confirmed
                App.MainWindow.DispatcherQueue.TryEnqueue(() =>
                {
                    IsCapturing = true;
                    StatusText = "Capturing...";
                    StatusIndicatorFill = new SolidColorBrush(Colors.Green);
                    _uiUpdateTimer.Start();
                });
                // Send the start command only AFTER we are connected and UI is updated
                await _socket.EmitAsync("start_capture");
            };

            _socket.OnDisconnected += (sender, e) =>
            {
                App.MainWindow.DispatcherQueue.TryEnqueue(() =>
                {
                    IsCapturing = false;
                    StatusText = "Disconnected";
                    StatusIndicatorFill = new SolidColorBrush(Colors.Gray);
                    _uiUpdateTimer.Stop();
                });
            };

            _socket.On("new_flow", response =>
            {
                try
                {
                    var flow = JsonSerializer.Deserialize<FlowData>(response.GetValue<JsonElement>(0).GetRawText());
                    if (flow != null)
                    {
                        lock (_flowBatch) { _flowBatch.Add(flow); }
                    }
                }
                catch { /* Ignore malformed data */ }
            });

            try
            {
                await _socket.ConnectAsync();
            }
            catch (Exception ex)
            {
                StatusText = $"Connection Failed: {ex.Message}";
            }
        }

        [RelayCommand(CanExecute = nameof(CanStart))]
        private async Task StartCaptureAsync()
        {
            await ConnectAndStartAsync();
        }

        [RelayCommand(CanExecute = nameof(CanStop))]
        private async Task StopCaptureAsync()
        {
            if (_socket != null && _socket.Connected)
            {
                await _socket.EmitAsync("stop_capture");
                await _socket.DisconnectAsync();
            }
        }

        private bool CanStart() => !IsCapturing;
        private bool CanStop() => IsCapturing;

        private void UiUpdateTimer_Tick(object? sender, object e)
        {
            List<FlowData> currentBatch;
            lock (_flowBatch)
            {
                if (_flowBatch.Count == 0) return;
                currentBatch = new List<FlowData>(_flowBatch);
                _flowBatch.Clear();
            }

            foreach (var flow in currentBatch)
            {
                Flows.Insert(0, flow);
            }
        }
    }
}

