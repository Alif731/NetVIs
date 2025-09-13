using Microsoft.UI.Xaml;
using NetVis.UI.ViewModels;

namespace NetVis.UI
{
    public sealed partial class MainWindow : Window
    {
        public MainViewModel ViewModel { get; }

        public MainWindow()
        {
            this.InitializeComponent();
            ViewModel = new MainViewModel();
            this.Title = "NetVis";
        }
    }
}

